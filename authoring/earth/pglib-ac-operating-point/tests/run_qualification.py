"""Execute case5 PGLib AC-OPF and AC-PF cases and record evidence."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SPEC = importlib.util.spec_from_file_location("pglib_run", ROOT / "run.py")
RUN = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUN)
CHECK_SPEC = importlib.util.spec_from_file_location("pglib_check", ROOT / "check.py")
CHECK = importlib.util.module_from_spec(CHECK_SPEC)
CHECK_SPEC.loader.exec_module(CHECK)
ORACLE_SPEC = importlib.util.spec_from_file_location("pglib_oracle", ROOT / "oracle.py")
ORACLE = importlib.util.module_from_spec(ORACLE_SPEC)
ORACLE_SPEC.loader.exec_module(ORACLE)


def main() -> None:
    cases = json.loads((ROOT / "cases.json").read_text(encoding="utf-8"))
    records = []
    for case in cases:
        output = {
            "request": case["request"],
            **RUN.run({"request": case["request"]}, {}),
        }
        parameters = {
            "reference": case["expected"],
            "inputs": {"request": case["request"]},
            "scope": "PGLib v23.07 case5_pjm AC solve",
            "atol": case["atol"],
            "rtol": case["rtol"],
        }
        assert CHECK.check(output, {}), f"independent invariant failed: {case['id']}"
        assert ORACLE.check(output, parameters), (
            f"upstream/reference comparison failed: {case['id']}"
        )
        records.append({"case": case["id"], "passed": True, "result": output["result"]})
    report = {
        "component": "pglib-ac-operating-point",
        "cases_passed": len(records),
        "cases": records,
    }
    evidence = ROOT.parent / "evidence"
    evidence.mkdir(exist_ok=True)
    (evidence / "pglib-case5-qualification.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
