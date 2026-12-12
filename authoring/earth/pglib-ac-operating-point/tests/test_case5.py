"""Run pinned PGLib-OPF case5 and verify the independent constraints/oracles."""

from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RUN = _load("run")
CHECK = _load("check")
ORACLE = _load("oracle")
CASES = json.loads((ROOT / "cases.json").read_text(encoding="utf-8"))


class PGLibCase5Tests(unittest.TestCase):
    def test_official_ac_opf_reference(self) -> None:
        case = CASES[0]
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
        self.assertTrue(CHECK.check(output, {}))
        self.assertTrue(ORACLE.check(output, parameters))

    def test_ac_power_flow_reference(self) -> None:
        case = CASES[1]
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
        self.assertTrue(CHECK.check(output, {}))
        self.assertTrue(ORACLE.check(output, parameters))


if __name__ == "__main__":
    unittest.main()
