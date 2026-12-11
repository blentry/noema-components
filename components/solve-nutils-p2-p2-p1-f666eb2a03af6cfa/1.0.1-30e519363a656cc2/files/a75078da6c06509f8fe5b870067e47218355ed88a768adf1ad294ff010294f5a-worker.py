"""Solve one mesh with the pinned stationary Nutils FSI kernel."""

import ctypes as ct
from datetime import datetime, timezone
import errno
import importlib.metadata as metadata
import os
from pathlib import Path
import platform
import re
import resource
import socket
import subprocess
import sys
from time import monotonic

from common import RESIDUAL_TOL, read_json, sha256, write_json


def forbid_network():
    lib = ct.CDLL("libseccomp.so.2")
    lib.seccomp_init.restype = ct.c_void_p
    lib.seccomp_init.argtypes = [ct.c_uint32]
    lib.seccomp_syscall_resolve_name.argtypes = [ct.c_char_p]
    lib.seccomp_rule_add.argtypes = [ct.c_void_p, ct.c_uint32, ct.c_int, ct.c_uint]
    lib.seccomp_load.argtypes = [ct.c_void_p]
    lib.seccomp_release.argtypes = [ct.c_void_p]
    context = lib.seccomp_init(0x7FFF0000)  # SCMP_ACT_ALLOW
    if not context:
        raise RuntimeError("cannot initialize offline seccomp filter")
    try:
        for name in (b"socket", b"connect"):
            number = lib.seccomp_syscall_resolve_name(name)
            if number < 0 or lib.seccomp_rule_add(context, 0x00050000 | errno.EPERM, number, 0):
                raise RuntimeError(f"cannot install seccomp rule for {name!r}")
        if lib.seccomp_load(context):
            raise RuntimeError("cannot start offline seccomp filter")
    finally:
        lib.seccomp_release(context)
    try:
        with socket.socket():
            pass
    except PermissionError as exc:
        if exc.errno == errno.EPERM:
            return
        raise
    raise RuntimeError("offline filter allowed an Internet socket")


def enforce_limits():
    cpus = sorted(os.sched_getaffinity(0))[:4]
    os.sched_setaffinity(0, cpus)
    original = resource.getrlimit(resource.RLIMIT_AS)[1]
    cap = 14 * 1024**3
    if original != resource.RLIM_INFINITY:
        cap = min(cap, original)
    resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
    forbid_network()
    print(f"CPU affinity: {cpus}; address space cap: {cap} bytes; sockets blocked by seccomp", flush=True)
    return cpus, cap


def versions():
    packages = ("noema", "nutils", "numpy", "scipy", "meshio", "treelog", "jsonschema")
    result = {"python": platform.python_version(), **{p: metadata.version(p) for p in packages}}
    for package in ("libumfpack6", "libseccomp2", "time", "coreutils"):
        result[package] = subprocess.check_output(
            ["/usr/bin/dpkg-query", "-W", "-f=${Version}", package], text=True
        ).strip()
    return result


def diagnostics(topo, geom, args, displacement, velocity):
    import numpy as np
    from nutils import function

    ref = geom / "m"
    current = ref + displacement / "m"
    jacobian = np.linalg.det(function.grad(current, ref))
    fluid = topo["fluid"]
    result = {
        f"min_deformation_jacobian_{region}": float(
            topo[region].sample("gauss", 4).eval(jacobian, arguments=args).min()
        )
        for region in ("fluid", "solid")
    }
    for name in ("inlet", "outlet"):
        boundary = fluid.boundary[name]
        flux = (velocity / "m/s") @ function.normal(current)
        result[f"{name}_flux_m2_s"] = float(
            boundary.integrate(flux * function.J(current), degree=4, arguments=args)
        )
    result["net_flux_m2_s"] = result["inlet_flux_m2_s"] + result["outlet_flux_m2_s"]
    return result


def solve(spec):
    from nutils import matrix, parallel
    from nutils.SI import Acceleration, Density, Length, Pressure, Velocity, Viscosity
    import treelog

    import export_fields
    import sparse_lu
    import turek

    level, path = spec["level"], Path(spec["mesh"])
    p = spec["physical"]
    s, f = p["solid"], p["fluid"]
    domain = turek.Domain(
        channel_length=Length(f"{p['channel_length_m']}m"),
        channel_height=Length(f"{p['channel_height_m']}m"),
        x_center=Length(f"{p['cylinder_center_m'][0]}m"),
        y_center=Length(f"{p['cylinder_center_m'][1]}m"),
        cylinder_radius=Length(f"{p['cylinder_radius_m']}m"),
        structure_length=Length(f"{p['beam_length_m']}m"),
        structure_thickness=Length(f"{p['beam_thickness_m']}m"),
        mesh_file=str(path),
    )
    solid = turek.Solid(
        density=Density(f"{s['density_kg_m3']}kg/m3"),
        poisson_ratio=s["poisson"],
        shear_modulus=Pressure(f"{s['shear_Pa']}Pa"),
        gravity=Acceleration(f"{s['gravity_m_s2']}m/s2"),
    )
    fluid = turek.Fluid(
        density=Density(f"{f['density_kg_m3']}kg/m3"),
        viscosity=Viscosity(f"{f['viscosity_Pa_s']}Pa*s"),
        velocity=Velocity(f"{f['mean_inlet_m_s']}m/s"),
    )
    output = Path(spec["stage_dir"])

    def export(topo, geom, args, **fields):
        record = export_fields.export_level(
            output=output, level=level, mesh_file=path, topo=topo, geom=geom, args=args, **fields
        )
        record["h_mm"] = spec["mesh_record"]["h_mm"]
        return record, diagnostics(topo, geom, args, fields["displacement"], fields["velocity"])

    class IterationLog(treelog.StdoutLog):
        def __init__(self):
            super().__init__()
            self.residuals = []

        def write(self, message, level):
            super().write(message, level)
            match = re.fullmatch(r"residual norm: (\S+)(?: \(\d+%\))?", message)
            if match and self.currentcontext[-1].startswith("iter "):
                self.residuals.append(float(match[1]))

    log = IterationLog()
    with treelog.set(log), parallel.maxprocs(1), matrix.backend(sparse_lu):
        record, checks = turek.main(domain, solid, fluid, dynamic=None, post_solve=export)
    checks["newton_scaled_residual_l2_log"] = log.residuals[-1]
    checks["newton_iterations"] = len(log.residuals) - 1
    if not (0 <= log.residuals[-1] <= RESIDUAL_TOL):
        raise RuntimeError(f"{level}: final Newton residual does not meet the kernel tolerance")
    return record, checks


def main():
    spec = read_json(sys.argv[1])
    start = monotonic()
    started = datetime.now(timezone.utc).isoformat()
    cpus, memory = enforce_limits()
    runtime = versions()
    print(f"{started} {spec['level']} mesh {spec['mesh_record']['sha256']}", flush=True)
    print(runtime, flush=True)
    record, checks = solve(spec)
    output = Path(spec["stage_dir"])
    result = {
        "record": record,
        "checks": checks,
        "csv_sha256": sha256(output / record["field"]),
        "started_utc": started,
        "finished_utc": datetime.now(timezone.utc).isoformat(),
        "wall_seconds": monotonic() - start,
        "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "solver": "Nutils monolithic Newton / SuiteSparse UMFPACK",
        "python": sys.executable,
        "versions": runtime,
        "limits": {"cpus": cpus, "address_space_bytes": memory, "timeout_seconds": 3600},
        "network": "seccomp: socket and connect denied and tested",
    }
    write_json(output / f"{spec['level']}.result.json", result)
    print(f"completed {spec['level']} in {result['wall_seconds']:.1f}s", flush=True)


if __name__ == "__main__":
    main()
