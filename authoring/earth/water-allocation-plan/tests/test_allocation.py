"""Qualify lexicographic water-allocation cases and conservation invariants."""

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


RUN, CHECK, ORACLE = _load("run"), _load("check"), _load("oracle")
CASES = json.loads((ROOT / "cases.json").read_text(encoding="utf-8"))


class AllocationTests(unittest.TestCase):
    def test_reference_allocations(self) -> None:
        for case in CASES:
            with self.subTest(case=case["id"]):
                output = {
                    "request": case["request"],
                    **RUN.run({"request": case["request"]}, {}),
                }
                parameters = {
                    "reference": case["expected"],
                    "inputs": {"request": case["request"]},
                    "scope": "lexicographic water-allocation reference network",
                }
                self.assertTrue(CHECK.check(output, {}))
                self.assertTrue(ORACLE.check(output, parameters))

    def test_duplicate_route_rows_rejected(self) -> None:
        case = CASES[1]
        output = {
            "request": case["request"],
            **RUN.run({"request": case["request"]}, {}),
        }
        output["result"]["allocations"].append(dict(output["result"]["allocations"][0]))
        self.assertFalse(CHECK.check(output, {}))


if __name__ == "__main__":
    unittest.main()
