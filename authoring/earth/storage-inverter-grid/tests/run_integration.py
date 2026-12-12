"""Offline end-to-end battery -> inverter -> AC network integration checks."""

from __future__ import annotations

import importlib.util
import json
import math
import os
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
EARTH = HERE.parent


def _load_component(slug: str, filename: str):
    path = EARTH / slug / f"{filename}.py"
    spec = importlib.util.spec_from_file_location(
        f"earth_{slug.replace('-', '_')}_{filename}", path
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def check_sign_handoff(inverter_output: dict, network_schedule: dict) -> bool:
    for field in ("battery_p_kw", "battery_q_kvar"):
        intended = inverter_output[field]
        connected = network_schedule.get(field, [0.0] * len(intended))
        if len(connected) != len(intended):
            return False
        if any(
            not math.isclose(a, b, abs_tol=1e-9, rel_tol=0.0)
            for a, b in zip(intended, connected)
        ):
            return False
    return True


def main() -> dict:
    case = json.loads((HERE / "tests" / "fixture.json").read_text(encoding="utf-8"))[0]
    request = case["battery_request"]
    dispatch = _load_component("battery-dispatch", "run").run({"request": request}, {})[
        "result"
    ]
    assert all(
        math.isclose(a, b, abs_tol=1e-8)
        for a, b in zip(dispatch["battery_p_kw"], case["expected_battery_p_kw"])
    )
    inverter_request = {
        "battery_p_kw": dispatch["battery_p_kw"],
        "q_command_kvar": case["q_command_kvar"],
        "inverter": case["inverter"],
    }
    inverter = _load_component("inverter-capability-limit", "run").run(
        {"request": inverter_request}, {"priority": "active"}
    )["result"]
    ac_request = {
        "storage_schedule": {
            "battery_p_kw": inverter["battery_p_kw"],
            "battery_q_kvar": inverter["battery_q_kvar"],
        },
        "network": case["network"],
        "storage_bus": case["storage_bus"],
    }
    assert check_sign_handoff(inverter, ac_request["storage_schedule"]), (
        "inverter P/Q signs changed at the AC network boundary"
    )
    ac_run = _load_component("ac-grid-storage-power-flow", "run")
    ac_check = _load_component("ac-grid-storage-power-flow", "check")
    ac_oracle = _load_component("ac-grid-storage-power-flow", "oracle")
    ac_result = ac_run.run({"request": ac_request}, {})["result"]
    ac_output = {"request": ac_request, "result": ac_result}
    assert ac_check.check(ac_output, {}), "AC P/Q accounting invariant failed"
    expected = {
        "snapshots": [
            {
                "bus_vm_pu": {"load-bus": case["expected_bus_vm_pu"][i]},
                "grid_p_mw": case["expected_grid_p_mw"][i],
            }
            for i in range(2)
        ]
    }
    oracle_parameters = {
        "reference": expected,
        "inputs": {"request": ac_request},
        "scope": "ac-grid-storage-power-flow",
        "atol": case["atol"],
        "rtol": case["rtol"],
    }
    assert ac_oracle.check(ac_output, oracle_parameters), (
        "AC independent reference comparison failed"
    )

    reversed_active = {
        "battery_p_kw": [-value for value in inverter["battery_p_kw"]],
        "battery_q_kvar": inverter["battery_q_kvar"],
    }
    reversed_reactive = {
        "battery_p_kw": inverter["battery_p_kw"],
        "battery_q_kvar": [-value for value in inverter["battery_q_kvar"]],
    }
    assert not check_sign_handoff(inverter, reversed_active), (
        "sign-reversed active power was not detected at the interface"
    )
    assert not check_sign_handoff(inverter, reversed_reactive), (
        "sign-reversed reactive power was not detected at the interface"
    )

    artifact = {
        "dispatch": dispatch,
        "inverter": inverter,
        "network": ac_result,
        "active_sign_error_rejected": True,
        "reactive_sign_error_rejected": True,
    }
    evidence_dir = Path(os.environ.get("EARTH_EVIDENCE_DIR", HERE / "tests")).resolve()
    evidence_dir.mkdir(parents=True, exist_ok=True)
    output_path = evidence_dir / "storage-inverter-grid-integration.json"
    output_path.write_text(json.dumps(artifact, indent=2) + "\n", encoding="utf-8")
    artifact["evidence_path"] = str(output_path)
    print(json.dumps(artifact, indent=2))
    return artifact


if __name__ == "__main__":
    main()
