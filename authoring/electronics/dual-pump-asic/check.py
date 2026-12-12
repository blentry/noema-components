"""Check the delivered stream independently of the implementation log."""

import base64
import hashlib
import json
import math
import os
import subprocess
from pathlib import Path

# The caller can be a Noema venv. Use the bundled CPython 3.12 KLayout bindings.
INSPECT = """
from collections import Counter
import json
import sys
import klayout.db as db

layout = db.Layout()
layout.read_bytes(sys.stdin.buffer.read())
top = layout.top_cell()
if any(cell.is_empty() for cell in layout.each_cell()):
    raise ValueError("unresolved cell in GDS")
labels = sorted(
    shape.text.string
    for layer in layout.layer_indices()
    for shape in top.shapes(layer).each() if shape.is_text()
)
cells = Counter(inst.cell.name for inst in top.each_inst())
standard = {name.removeprefix("sky130_fd_sc_hd__"): count
            for name, count in cells.items() if name.startswith("sky130_fd_sc_hd__")}
logic = {name: count for name, count in standard.items()
         if not name.startswith(("tap", "fill"))}
box = top.dbbox()
print(json.dumps({
    "top": top.name, "labels": labels, "logic": logic,
    "die_um": [round(box.width(), 6), round(box.height(), 6)],
    "placed_cells": sum(standard.values()),
    "vias": sum(count for name, count in cells.items() if name.endswith(("_PR", "_PR_MR"))),
}))
"""

PINS = sorted(
    [
        "VDD",
        "VSS",
        "clk",
        "reset_n",
        "power_good",
        "safety_ok",
        "rearm",
        "armed",
        "auto_mode",
        "auto_request[0]",
        "auto_request[1]",
        "manual_request[0]",
        "manual_request[1]",
        "pump_command[0]",
        "pump_command[1]",
        "pump_fault[0]",
        "pump_fault[1]",
    ]
)
LOGIC = {
    "dfrtp_1": 1,
    "nor2_1": 2,
    "a31o_1": 1,
    "nand3_1": 2,
    "nor3_1": 3,
    "mux2i_1": 2,
}


def _check(outputs):
    if set(outputs) != {"request", "result"} or outputs["request"] != {
        "profile": "sky130hd-dual-pump-20ns"
    }:
        return False
    result = outputs["result"]
    stats = result["stats"]
    if result["platform"] != "sky130hd" or result["top"] != "dual_pump_controller":
        return False
    if stats["openroad"] != "26Q2-2517-g7304ba78ad" or stats["klayout"] != "0.30.14":
        return False
    if stats["lvs_match"] is not True:
        return False
    for field in ("route_violations", "klayout_violations", "antenna_violations"):
        if type(stats[field]) is not int or stats[field] != 0:
            return False
    for field in ("setup_slack_ns", "hold_slack_ns"):
        slack = stats[field]
        if (
            type(slack) not in (int, float)
            or not math.isfinite(slack)
            or not 0 <= slack < 20
        ):
            return False
    if stats["extracted_nets"] != 23 or stats["logic_cells"] != sum(LOGIC.values()):
        return False
    if type(stats["wire_length_um"]) is not int or stats["wire_length_um"] <= 0:
        return False
    if stats["pins"] != len(PINS) or stats["die_um"] != [64, 64]:
        return False

    trace = result["rtl_trace"]
    if len(trace) != 27 or result["gate_trace"] != trace:
        return False
    # These observations are taken while the clock is between active edges.
    for trip in (8, 12, 16, 21, 26):
        if (
            trace[trip - 2][2] == 0
            or trace[trip - 1][1:] != [0, 0]
            or trace[trip][1:] != [0, 0]
        ):
            return False
    previous = 0
    for time_ps, armed, commands in trace:
        if any(type(value) is not int for value in (time_ps, armed, commands)):
            return False
        if time_ps <= previous or armed not in (0, 1) or not 0 <= commands <= 3 * armed:
            return False
        previous = time_ps

    raw = base64.b64decode(result["gds_base64"], validate=True)
    if (
        len(raw) != result["gds_bytes"]
        or hashlib.sha256(raw).hexdigest() != result["gds_sha256"]
    ):
        return False
    root = Path(os.environ["NOEMA_ASIC_ROOT"])
    if (
        result["toolchain_sha256"]
        != json.loads((root / "manifest.json").read_text())["sha256"]
    ):
        return False
    child = subprocess.run(
        ["/usr/bin/python3", "-B", "-S", "-c", INSPECT],
        input=raw,
        env={"PYTHONPATH": str(root / "python")},
        capture_output=True,
        timeout=30,
        check=False,
    )
    if child.returncode:
        return False
    layout = json.loads(child.stdout)
    return (
        layout["labels"] == PINS
        and layout["logic"] == LOGIC
        and layout["top"] == result["top"]
        and layout["die_um"] == stats["die_um"]
        and layout["placed_cells"] == stats["placed_cells"] > stats["logic_cells"]
        and layout["vias"] == stats["vias"] > 0
    )


def check(outputs, parameters):
    try:
        return _check(outputs)
    except (
        KeyError,
        IndexError,
        TypeError,
        ValueError,
        OverflowError,
        subprocess.TimeoutExpired,
    ):
        return False
