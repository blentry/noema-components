"""Synthesize and route the fixed demonstrator, then verify the streamed layout."""

import base64
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOP = "dual_pump_controller"
LIB = "sky130hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
REQUEST = {"profile": "sky130hd-dual-pump-20ns"}
MATERIALS = (
    f"{TOP}.v",
    f"tb_{TOP}.v",
    "constraint.sdc",
    "io_constraints.tcl",
    "implement.tcl",
)


def _execute(work, *args, **environment):
    process = subprocess.run(
        args,
        check=False,
        cwd=work,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        env={
            "PATH": "/usr/bin:/bin",
            "HOME": str(work),
            "LANG": "C.UTF-8",
            **environment,
        },
        timeout=180,
    )
    if process.returncode:
        raise RuntimeError(
            f"{args[0]} failed ({process.returncode})\n{process.stdout[-2500:]}"
        )
    return process.stdout


def _simulate(work, source):
    _execute(
        work,
        "/usr/bin/iverilog",
        "-g2012",
        "-s",
        f"tb_{TOP}",
        "-o",
        "sim",
        source,
        f"tb_{TOP}.v",
    )
    trace = _execute(work, "/usr/bin/vvp", "sim")
    observed = []
    for line in trace.splitlines():
        if line.startswith("OBS:"):
            _, index, time_ps, armed, commands = line.split(":")
            if int(index) != len(observed) + 1:
                raise RuntimeError("Non-sequential simulation transcript")
            observed.append([int(time_ps), int(armed), int(commands, 2)])
    if len(observed) != 27 or "PASS:27" not in trace.splitlines():
        raise RuntimeError(f"Incomplete simulation of {source}\n{trace}")
    return observed


def _last(pattern, report):
    matches = re.findall(pattern, report, re.MULTILINE)
    if not matches:
        raise RuntimeError(f"Missing implementation report field {pattern}")
    return matches[-1]


def _implement(work, root):
    _execute(
        work,
        "/usr/bin/yosys",
        "-p",
        (
            f"read_verilog {TOP}.v; synth -top {TOP} -noabc; "
            f"dfflibmap -liberty {LIB}; abc -liberty {LIB}; clean; "
            "write_verilog -noattr -noexpr -nodec -nohex -simple-lhs synth.v"
        ),
    )
    report = _execute(
        work,
        root / "bin/openroad",
        "-no_init",
        "-exit",
        "implement.tcl",
        LD_LIBRARY_PATH=str(root / "lib"),
        OMP_NUM_THREADS="1",
    )
    violations = int(_last(r"Number of violations = (\d+)", report))
    if (work / "route.drc").stat().st_size or violations:
        raise RuntimeError("TritonRoute reported unresolved DRC violations")
    for net in ("VDD", "VSS"):
        if f"All shapes on net {net} are connected." not in report:
            raise RuntimeError(f"Incomplete power grid on {net}")
    # Simulate the post-route netlist with functional models derived from Liberty.
    _execute(
        work,
        "/usr/bin/yosys",
        "-p",
        (
            f"read_liberty -ignore_miss_func -ignore_miss_data_latch {LIB}; "
            f"read_verilog logic.v; hierarchy -check -top {TOP}; write_verilog -noattr gates.v"
        ),
    )
    setup, hold = map(float, _last(r"^SETUP=(\S+) HOLD=(\S+)", report))
    if not all(math.isfinite(value) and value >= 0 for value in (setup, hold)):
        raise RuntimeError("Negative or invalid post-route timing slack")
    layout = (work / "layout.def").read_text()
    nets = int(_last(r"^NETS (\d+) ;", layout))
    spef = (work / "route.spef").read_text()
    if len(re.findall(r"^\*D_NET ", spef, re.MULTILINE)) != nets:
        raise RuntimeError("Incomplete post-route RC extraction")
    return {
        "openroad": _last(r"^OpenROAD (\S+)", report),
        "die_um": [
            int(n) / 1000
            for n in _last(r"^DIEAREA \( 0 0 \) \( (\d+) (\d+) \)", layout)
        ],
        "pins": int(_last(r"^PINS (\d+) ;", layout)),
        "placed_cells": int(_last(r"^COMPONENTS (\d+) ;", layout)),
        "logic_cells": (work / "logic.v").read_text().count("sky130_fd_sc_hd__"),
        "extracted_nets": nets,
        "wire_length_um": int(_last(r"^Total wire length = (\d+) um", report)),
        "vias": int(_last(r"^Total number of vias = (\d+)", report)),
        "route_violations": violations,
        "antenna_violations": int(_last(r"Found (\d+) net violations", report)),
        "setup_slack_ns": round(setup, 6),
        "hold_slack_ns": round(hold, 6),
    }


def _stream_and_verify(work, root):
    # The platform template expects a merged LEF. Use the same two files as OpenROAD.
    tech = (work / "sky130hd/sky130hd.lyt").read_text()
    lefs = "".join(
        f"<lef-files>sky130hd/lef/sky130_fd_sc_hd{suffix}</lef-files>"
        for suffix in (".tlef", "_merged.lef")
    )
    tech = tech.replace("./platforms/sky130hd/", "./").replace(
        "<lef-files>merged.lef</lef-files>", lefs
    )
    (work / "tech.lyt").write_text(tech)
    env = {"PYTHONPATH": str(root / "python")}
    python = ["/usr/bin/python3", "-B", "-S"]
    util = root / "util"
    _execute(
        work,
        *python,
        util / "def2stream.py",
        "--design-name",
        TOP,
        "--in-def",
        "layout.def",
        "--in-files",
        "sky130hd/gds/sky130_fd_sc_hd.gds",
        "--tech-file",
        "tech.lyt",
        "--out-file",
        "merged.gds",
        **env,
    )
    # Suppress wall-clock metadata before verifying the exact bytes to be delivered.
    version = _execute(
        work,
        *python,
        "-c",
        """
import klayout.db as db
layout = db.Layout()
layout.read("merged.gds")
options = db.SaveLayoutOptions()
options.gds2_write_timestamps = False
layout.write("final.gds", options)
print(db.__version__)
""",
        **env,
    ).strip()
    drc = _execute(
        work,
        *python,
        util / "klayout_drc.py",
        "--deck",
        "sky130hd/drc/sky130hd_drc.py",
        "--in-gds",
        "final.gds",
        "--report-file",
        "drc.lyrdb",
        **env,
    )
    violations = int(_last(r"Total violations: (\d+)", drc))
    if violations or not (work / "drc.lyrdb").stat().st_size:
        raise RuntimeError(f"SKY130hd DRC failed\n{drc[-1000:]}")
    cdl = (
        (work / "sky130hd/cdl/sky130hd.cdl").read_bytes()
        + b"\n"
        + (work / "top.cdl").read_bytes()
    )
    (work / "schematic.cdl").write_bytes(cdl)
    lvs = _execute(
        work,
        *python,
        util / "klayout_lvs.py",
        "--deck",
        "sky130hd/lvs/sky130hd_lvs.py",
        "--in-gds",
        "final.gds",
        "--report-file",
        "lvs.lvsdb",
        "--cdl-file",
        "schematic.cdl",
        "--top-cell",
        TOP,
        **env,
    )
    # The ORFS utilities also exit zero on a failed comparison.
    if (
        "Congratulations! Netlists match." not in lvs
        or not (work / "lvs.lvsdb").stat().st_size
    ):
        raise RuntimeError(f"SKY130hd LVS failed\n{lvs[-1000:]}")
    return {"klayout": version, "klayout_violations": violations, "lvs_match": True}


def run(inputs, parameters):
    if inputs != {"request": REQUEST}:
        raise ValueError("Expected the sky130hd-dual-pump-20ns profile")
    root = Path(os.environ["NOEMA_ASIC_ROOT"]).resolve()
    manifest = json.loads((root / "manifest.json").read_text())
    for name, expected in manifest["files"].items():
        with (root / name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError(f"ASIC installation digest mismatch for {name}")
    with tempfile.TemporaryDirectory(prefix="pump-asic-") as directory:
        work = Path(directory)
        (work / "sky130hd").symlink_to(root / "sky130hd", target_is_directory=True)
        for name in MATERIALS:
            shutil.copyfile(HERE / name, work / name)
        rtl = _simulate(work, f"{TOP}.v")
        stats = _implement(work, root)
        gates = _simulate(work, "gates.v")
        if gates != rtl:
            raise RuntimeError("Post-route simulation differs from RTL")
        stats.update(_stream_and_verify(work, root))
        gds = (work / "final.gds").read_bytes()
        return {
            "result": {
                "top": TOP,
                "platform": "sky130hd",
                "toolchain_sha256": manifest["sha256"],
                "rtl_trace": rtl,
                "gate_trace": gates,
                "stats": stats,
                "gds_base64": base64.b64encode(gds).decode("ascii"),
                "gds_bytes": len(gds),
                "gds_sha256": hashlib.sha256(gds).hexdigest(),
            }
        }
