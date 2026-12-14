"""Check eligibility and refusals across changed tariff and action boundaries."""

import json
import unittest
from copy import deepcopy
from pathlib import Path
from runpy import run_path

from check import check
from oracle import check as compare
from run import run

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((ROOT / "cases.json").read_bytes())
CERTIFY = run_path(str(ROOT.parent / "water-exchange-certificate/run.py"))["run"]


class PriceTests(unittest.TestCase):
    def test_frozen_examples(self):
        for case in CASES:
            inputs = {"request": case["request"], **case["inputs"]}
            out = inputs | run(inputs, {})
            self.assertTrue(check(out, {}))
            params = {
                "scope": "water-price-proof",
                "inputs": inputs,
                "reference": case["expected"],
            }
            self.assertTrue(compare(out, params))
            out["result"]["optimal"]["verdict"] = "conflict"
            self.assertFalse(check(out, {}))

    def test_reject_stale_or_invented_certificate(self):
        for key in ("receipt", "threshold", "amount", "withdrawal"):
            inputs = deepcopy(CASES[0]["inputs"]) | {
                "request": {"lower": 2, "upper": 2}
            }
            if key == "receipt":
                inputs["facts"]["executed_first_day"] = {
                    "receipt": "urn:purchased",
                    "reservoir_m3": 0,
                    "purchase_m3": 10,
                }
            elif key == "threshold":
                inputs["certificate"]["optimal_prices"]["lower"] = 1
            elif key == "amount":
                inputs["schedule"]["cost"] = 30
            else:
                inputs["certificate"]["corners"].pop(1)
            with self.assertRaises(ValueError):
                run(inputs, {})

    def test_condition_can_hold_only_at_interior_price(self):
        facts = CASES[0]["inputs"]["facts"]
        schedule = {"reservoir_m3": [5, 5], "purchase_m3": [5, 5], "cost": 40}
        cert = CERTIFY({"request": facts, "schedule": schedule}, {})["result"]
        self.assertEqual(cert["optimal_prices"], {"lower": 3, "upper": 3})
        values = {
            "request": {"lower": 2, "upper": 4},
            "facts": facts,
            "schedule": schedule,
            "certificate": cert,
        }
        result = run(values, {})
        self.assertTrue(check(values | result, {}))
        self.assertEqual(result["result"]["optimal"]["verdict"], "unknown")
        self.assertEqual(result["result"]["cost"]["verdict"], "unknown")

    def test_reversed_negative_or_nonfinite_interval(self):
        for lo, hi in ((7, 4), (-1, 0), (0, float("inf")), (False, 2)):
            with self.assertRaises(ValueError):
                run(CASES[0]["inputs"] | {"request": {"lower": lo, "upper": hi}}, {})
