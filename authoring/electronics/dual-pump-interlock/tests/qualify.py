"""Run the offline exhaustive vectors and both independent checkers."""

import copy
import importlib.util
import json
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _module(name, filename):
    spec = importlib.util.spec_from_file_location(name, filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


runner = _module("dual_pump_run", ROOT / "run.py")
checker = _module("dual_pump_check", ROOT / "check.py")
oracle = _module("dual_pump_oracle", ROOT / "oracle.py")
cases = json.loads((ROOT / "cases.json").read_text(encoding="utf-8"))
tools = {
    "yosys": os.environ.get("NOEMA_YOSYS"),
    "iverilog": os.environ.get("NOEMA_IVERILOG"),
    "vvp": os.environ.get("NOEMA_VVP"),
    "nextpnr-ice40": os.environ.get("NOEMA_NEXTPNR_ICE40"),
    "icepack": os.environ.get("NOEMA_ICEPACK"),
}
tools = {name: path for name, path in tools.items() if path}
parameters = {
    "tools": tools,
    "iverilog_base": os.environ.get("NOEMA_IVERILOG_BASE"),
    "iverilog_vpi_path": os.environ.get("NOEMA_IVERILOG_VPI_PATH"),
}

for case in cases:
    inputs = {"request": case["request"]}
    outputs = {"request": case["request"], **runner.run(inputs, parameters)}
    if outputs["result"]["observations"] != case["expected"]["observations"]:
        raise SystemExit(f"Reference mismatch in case {case['id']}")
    if not checker.check(outputs, {}):
        raise SystemExit(f"Implementation check failed in case {case['id']}")
    if not oracle.check(
        outputs,
        {
            "reference": case["expected"],
            "inputs": inputs,
            "scope": "all 256 Boolean input states",
        },
    ):
        raise SystemExit(f"Independent oracle failed in case {case['id']}")

    mutated = copy.deepcopy(outputs)
    mutated["result"]["observations"][0]["pump_command"] ^= 1
    if checker.check(mutated, {}):
        raise SystemExit("Checker accepted a changed output vector")

    implementation = outputs["result"]["implementation"]
    print(
        f"PASS {case['id']}: {len(case['request']['vectors'])} vectors, "
        f"device={implementation['device']}, "
        f"logic_cells={implementation['utilization']['ICESTORM_LC']['used']}, "
        f"io_cells={implementation['utilization']['SB_IO']['used']}, "
        f"async_delay={implementation['max_async_path_delay_ns']} ns, "
        f"bitstream_sha256={implementation['bitstream_sha256']}, "
        f"netlist_cells={implementation['netlist_cell_counts']}"
    )
