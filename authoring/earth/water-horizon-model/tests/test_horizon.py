"""Execute both upstream components and compare to the independent linear route."""

import json
import unittest
from pathlib import Path
from runpy import run_path

import prepare
from check import check
from oracle import check as compare
from run import run

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((ROOT / "cases.json").read_bytes())


def upstream(component, inputs):
    return run_path(str(ROOT.parent / component / "run.py"))["run"](inputs, {})[
        "result"
    ]


class HorizonTests(unittest.TestCase):
    def replay(self, facts, price):
        inputs = {"request": facts, "price": {"unit_cost": price}}
        inputs["allocation"] = upstream(
            "water-allocation-plan", prepare.allocation(inputs, {})
        )
        inputs["balance"] = upstream(
            "reservoir-water-balance", prepare.balance(inputs, {})
        )
        outputs = inputs | run(inputs, {})
        self.assertTrue(check(outputs, {}))
        model = outputs["result"]["model"]
        candidate = upstream("finite-linear-solve", {"request": model})
        proof = upstream(
            "finite-linear-proof", {"request": model, "candidate": candidate}
        )
        self.assertEqual(proof["optimal"]["verdict"], "pass")
        self.assertEqual(proof["cost"]["value"], outputs["result"]["schedule"]["cost"])
        return outputs

    def test_fixed_examples(self):
        for case in CASES:
            answers = self.replay(case["request"], case["inputs"]["price"]["unit_cost"])
            params = {
                "reference": case["expected"],
                "scope": "water-horizon-model",
                "inputs": {"request": case["request"], **case["inputs"]},
            }
            self.assertTrue(compare(answers, params))
            answers["result"]["storage_m3"][1] += 1
            self.assertFalse(check(answers, {}))

    def test_price_flip_before_but_not_after_partial_action(self):
        facts = CASES[0]["request"]
        self.assertEqual(self.replay(facts, 2)["result"]["schedule"]["cost"], 30)
        past = {"receipt": "urn:meter:a", "reservoir_m3": 3, "purchase_m3": 7}
        result = self.replay(facts | {"executed_first_day": past}, 2)["result"]
        self.assertEqual(
            result["schedule"],
            {"reservoir_m3": [3, 7], "purchase_m3": [7, 3], "cost": 37},
        )

    def test_shared_stock_and_unequal_demands(self):
        facts = CASES[0]["request"] | {"demand_m3": [8, 14], "initial_storage_m3": 6}
        outputs = self.replay(facts, 5)
        self.assertEqual(outputs["result"]["storage_m3"], [6, 6, 0])
        outputs["result"]["model"]["constraints"]["inventory"]["rhs"] = 8
        self.assertFalse(check(outputs, {}))

    def test_invalid_inputs_before_invoke(self):
        for change in (
            {"first_unit_cost": True},
            {"initial_storage_m3": 11},
            {"incoming_m3": 5},
            {
                "executed_first_day": {
                    "receipt": "urn:bad",
                    "reservoir_m3": 4,
                    "purchase_m3": 7,
                }
            },
        ):
            with self.assertRaises(ValueError):
                self.replay(CASES[0]["request"] | change, 2)
