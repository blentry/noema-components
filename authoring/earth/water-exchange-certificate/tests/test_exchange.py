"""Check the closed-form price sets against small independent feasible grids."""

import json
import unittest
from fractions import Fraction
from itertools import product
from pathlib import Path

from check import check
from oracle import check as compare
from run import run

CASES = json.loads((Path(__file__).resolve().parents[1] / "cases.json").read_bytes())


class ExchangeTests(unittest.TestCase):
    def prove(self, facts, schedule):
        inputs = {"request": facts, "schedule": schedule}
        out = inputs | run(inputs, {})
        self.assertTrue(check(out, {}))
        return out

    def test_frozen_examples(self):
        for case in CASES:
            out = self.prove(case["request"], case["inputs"]["schedule"])
            parameters = {
                "scope": "water-exchange-certificate",
                "reference": case["expected"],
                "inputs": {"request": case["request"], **case["inputs"]},
            }
            self.assertTrue(compare(out, parameters))
            out["result"]["optimal_prices"]["lower"] += 1
            self.assertFalse(check(out, {}))

    def test_noncanonical_prices_unused_storage_and_partial_receipts(self):
        for a, c, past in product((0, 2, 5), (1, 2, 4), (None, 0, 2, 3)):
            action = (
                None
                if past is None
                else {"receipt": "urn:a", "reservoir_m3": past, "purchase_m3": 4 - past}
            )
            facts = {
                "demand_m3": [4, 5],
                "initial_storage_m3": 3,
                "reservoir_unit_cost": c,
                "first_unit_cost": a,
                "executed_first_day": action,
            }
            choices = [
                (x, y)
                for x in range(4)
                for y in range(4 - x)
                if past is None or past == x
            ]
            for x, y in choices:
                plan = {
                    "reservoir_m3": [x, y],
                    "purchase_m3": [4 - x, 5 - y],
                    "cost": 0,
                }
                domain = self.prove(facts, plan)["result"]["optimal_prices"]
                for p in (Fraction(t, 2) for t in range(14)):
                    bills = {
                        (i, j): (i + j) * c + (4 - i) * a + (5 - j) * p
                        for i, j in choices
                    }
                    covers = (
                        domain is not None
                        and p >= domain["lower"]
                        and (domain["upper"] is None or p <= domain["upper"])
                    )
                    self.assertEqual(covers, bills[x, y] == min(bills.values()))

    def test_supply_not_sufficient_for_feasibility(self):
        wrong = {"reservoir_m3": [10, 10], "purchase_m3": [0, 0], "cost": 20}
        result = self.prove(CASES[0]["request"], wrong)["result"]
        self.assertEqual(result["supply"]["verdict"], "pass")
        self.assertEqual(result["feasible"]["verdict"], "fail")
        self.assertIsNone(result["optimal_prices"])

    def test_past_action_cannot_be_replaced(self):
        wrong = {"reservoir_m3": [10, 0], "purchase_m3": [0, 10], "cost": 30}
        result = self.prove(CASES[1]["request"], wrong)["result"]
        self.assertFalse(result["feasible"]["matches_receipt"])
        self.assertIsNone(result["optimal_prices"])
