"""Test the independent closed-form Stallman analytical profile."""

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
CASE = json.loads((ROOT / "cases.json").read_text(encoding="utf-8"))[0]


class StallmanAnalyticalTests(unittest.TestCase):
    def test_fixed_closed_form_values(self) -> None:
        output = {
            "request": CASE["request"],
            **RUN.run({"request": CASE["request"]}, {}),
        }
        parameters = {
            "reference": CASE["expected"],
            "inputs": {"request": CASE["request"]},
            "scope": "Stallman analytical profile references",
            "atol": CASE["atol"],
        }
        self.assertTrue(CHECK.check(output, {}))
        self.assertTrue(ORACLE.check(output, parameters))

    def test_negative_depth_rejected(self) -> None:
        request = {**CASE["request"], "depths_m": [-0.1]}
        with self.assertRaises(ValueError):
            RUN.run({"request": request}, {})


if __name__ == "__main__":
    unittest.main()
