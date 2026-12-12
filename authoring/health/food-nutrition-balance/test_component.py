"""Offline qualification tests for the pinned-food recipe balance."""

import json
import unittest

import check as structural_check
import oracle
from run import run


class FoodBalanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open("cases.json", encoding="utf-8") as cases_file:
            cls.cases = json.load(cases_file)

    def test_fixed_references(self):
        for case in self.cases:
            with self.subTest(case=case["id"]):
                outputs = {
                    "request": case["request"],
                    **run({"request": case["request"]}, {}),
                }
                self.assertTrue(structural_check.check(outputs, {}))
                self.assertTrue(
                    oracle.check(
                        outputs,
                        {
                            "reference": case["expected"],
                            "inputs": {"request": case["request"]},
                            "scope": "SR Legacy mass-weighted recipe calculation",
                            "atol": case["atol"],
                            "rtol": case["rtol"],
                        },
                    )
                )

    def test_mass_balance_check_rejects_changed_mass(self):
        case = self.cases[0]
        outputs = {
            "request": case["request"],
            **run({"request": case["request"]}, {}),
        }
        outputs["result"]["recipe_mass_g"] += 1
        self.assertFalse(structural_check.check(outputs, {}))

    def test_unknown_food_id_fails(self):
        with self.assertRaises(ValueError):
            run({"request": {"ingredients": [{"food_id": "unknown", "mass_g": 10}]}}, {})


if __name__ == "__main__":
    unittest.main()
