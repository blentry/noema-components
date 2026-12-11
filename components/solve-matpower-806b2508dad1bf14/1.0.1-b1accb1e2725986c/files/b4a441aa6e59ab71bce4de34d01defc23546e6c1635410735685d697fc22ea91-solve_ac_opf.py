"""Run offline MATPOWER AC OPF from deterministic initializations."""

import hashlib
import json
import math
import os
import platform
from pathlib import Path
import re
import subprocess
import tempfile
import time


OCTAVE_SCRIPT = r"""
addpath(getenv('ACOPF_MATPOWER'));
assert(install_matpower(1, 0, 0) == 1, 'MATPOWER initialization failed');
mpc = loadcase(getenv('ACOPF_CASE'));
define_constants;
opt = mpoption('model', 'AC', 'opf.ac.solver', 'MIPS', ...
    'opf.v_cartesian', 0, 'opf.current_balance', 0, ...
    'opf.flow_lim', 'S', 'opf.ignore_angle_lim', 0, ...
    'opf.violation', 1e-10, 'mips.feastol', 1e-10, ...
    'mips.gradtol', 1e-10, 'mips.comptol', 1e-10, ...
    'mips.costtol', 1e-11, 'mips.max_it', 200, ...
    'exp.use_legacy_core', 1, 'verbose', 0, 'out.all', 0);
report.octave = version();
report.matpower = mpver();
report.mips = mipsver();
report.attempts = {};
for start = [1, 2, 3]
    row = struct('start_mode', start, 'success', false);
    started = tic();
    try
        r = runopf(mpc, mpoption(opt, 'opf.start', start));
        row.success = logical(r.success);
        row.objective = r.f;
        row.iterations = r.raw.output.iterations;
        row.message = r.raw.output.message;
        final = r.raw.output.hist(end);
        row.stopping = [final.feascond, final.gradcond, final.compcond, final.costcond];
        if r.success
            assert(rows(r.gen) == rows(mpc.gen), 'Generator rows were lost');
            assert(isequal(r.bus(:, BUS_I), mpc.bus(:, BUS_I)), 'Bus rows changed order');
            r.gen(mpc.gen(:, GEN_STATUS) <= 0, [PG, QG]) = 0;
            row.bus = num2cell(r.bus(:, [BUS_I, VM, VA]), 2);
            row.gen = num2cell(r.gen(:, [PG, QG]), 2);
            row.bus_multipliers = num2cell(r.bus(:, [LAM_P, LAM_Q, MU_VMAX, MU_VMIN]), 2);
        endif
    catch err
        row.success = false;
        row.message = err.message;
    end_try_catch
    row.elapsed_seconds = toc(started);
    report.attempts{end + 1} = row;
endfor
fid = fopen(getenv('ACOPF_RESULT'), 'w');
assert(fid >= 0, 'Cannot open local solver result');
fputs(fid, jsonencode(report));
fclose(fid);
"""


def run(values, _parameters, *, action_key):
    case_bytes = values["case_file"]
    settings = values["solver_settings"]
    matpower = Path(settings["matpower_root"])
    installer = matpower / "install_matpower.m"
    if not matpower.is_absolute() or not installer.is_file():
        raise ValueError("matpower_root must be an absolute MATPOWER installation path")
    installer_sha256 = hashlib.sha256(installer.read_bytes()).hexdigest()
    if not isinstance(case_bytes, bytes):
        raise TypeError("case_file must be a pinned MATPOWER source file")
    match = re.search(rb"(?m)^\s*function\s+mpc\s*=\s*([A-Za-z][A-Za-z0-9_]*)", case_bytes)
    if not match:
        raise ValueError("Expected a trusted MATPOWER M-file with a named mpc function")

    with tempfile.TemporaryDirectory(prefix="ac-opf-") as tmp:
        scratch = Path(tmp)
        case_dir = scratch / "case"
        case_dir.mkdir()
        case_path = case_dir / (match[1].decode("ascii") + ".m")
        case_path.write_bytes(case_bytes)
        driver_dir = scratch / "driver"
        driver_dir.mkdir()
        script = driver_dir / "solve.m"
        script.write_text(OCTAVE_SCRIPT, encoding="utf-8")
        result = scratch / "result.json"
        environment = os.environ.copy()
        environment.update(
            ACOPF_MATPOWER=str(matpower),
            ACOPF_CASE=str(case_path),
            ACOPF_RESULT=str(result),
            OPENBLAS_NUM_THREADS="1",
            OMP_NUM_THREADS="1",
            MKL_NUM_THREADS="1",
        )
        command = ["octave", "--no-gui", "--quiet", "--no-init-file", "--no-site-file",
                   script.relative_to(scratch).as_posix()]
        start = time.monotonic()
        child = subprocess.run(
            command, cwd=scratch, env=environment, capture_output=True,
            text=True, encoding="utf-8", timeout=300, check=False,
        )
        elapsed = time.monotonic() - start
        if child.returncode or not result.is_file():
            raise RuntimeError(f"Octave failed ({child.returncode}): {child.stderr}\n{child.stdout}")
        report = json.loads(result.read_text(encoding="utf-8"))

    if report["matpower"] != "8.1":
        raise ValueError(f"Expected MATPOWER 8.1, found {report['matpower']}")
    if not any(
        row["success"] and math.isfinite(row["objective"]) for row in report["attempts"]
    ):
        raise RuntimeError(f"No successful AC OPF solve: {report['attempts']}")
    net_devices = Path("/sys/class/net")
    route_table = Path("/proc/net/route")
    network = {}
    if net_devices.is_dir() and route_table.is_file():
        network = {
            "interfaces": sorted(path.name for path in net_devices.iterdir()),
            "ipv4_route_count": len(route_table.read_text().splitlines()[1:]),
        }
    report.update(
        python=platform.python_version(),
        network=network,
        action_key=action_key,
        input_sha256=hashlib.sha256(case_bytes).hexdigest(),
        staged_case=case_path.relative_to(scratch).as_posix(),
        matpower_root=str(matpower),
        matpower_installer_sha256=installer_sha256,
        command=command,
        return_code=child.returncode,
        stderr=child.stderr,
        stdout=child.stdout,
        elapsed_seconds=elapsed,
        settings={
            "model": "AC polar power balance",
            "solver": "MIPS",
            "matpower_core": "legacy",
            "branch_limit": "apparent power at both terminals",
            "angle_limits": True,
            "feasibility_gradient_complementarity_tolerances": 1e-10,
            "cost_change_tolerance": 1e-11,
            "max_iterations_per_start": 200,
            "blas_threads": 1,
        },
    )
    return {"solver_result": report}
