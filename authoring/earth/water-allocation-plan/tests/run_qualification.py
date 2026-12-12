"""Run pinned synthetic allocation cases and write an evidence report."""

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
    cases = json.loads((ROOT / "cases.json").read_text(encoding="utf-8"))
    run, check, oracle = _load("run"), _load("check"), _load("oracle")
    results = []
    for case in cases:
        output = {
            "request": case["request"],
            **run.run({"request": case["request"]}, {}),
        }
        parameters = {
            "reference": case["expected"],
            "inputs": {"request": case["request"]},
            "scope": "lexicographic water-allocation reference network",
        }
        assert check.check(output, {}), f"capacity or mass balance failed: {case['id']}"
        assert oracle.check(output, parameters), (
            f"independent allocation reference failed: {case['id']}"
        )
        results.append({"case": case["id"], "passed": True, "result": output["result"]})
    report = {
        "component": "water-allocation-plan",
        "cases_passed": len(results),
        "cases": results,
    }
    path = ROOT.parent / "evidence" / "water-allocation-qualification.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
