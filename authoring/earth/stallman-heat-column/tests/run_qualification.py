"""Qualification runner for the closed-form Stallman profile."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> None:
    case = json.loads((ROOT / "cases.json").read_text(encoding="utf-8"))[0]
    output = {
        "request": case["request"],
        **_load("run").run({"request": case["request"]}, {}),
    }
    parameters = {
        "reference": case["expected"],
        "inputs": {"request": case["request"]},
        "scope": "Stallman analytical profile references",
        "atol": case["atol"],
    }
    assert _load("check").check(output, {})
    assert _load("oracle").check(output, parameters)
    report = {
        "component": "stallman-heat-column",
        "analytic_case_passed": True,
        "result": output["result"],
    }
    path = ROOT.parent / "evidence" / "stallman-analytic-qualification.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
