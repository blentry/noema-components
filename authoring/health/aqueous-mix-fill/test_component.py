"""Offline tests for aqueous batch and theoretical fill mass balance."""

import json
import unittest

import check as structural_check
import oracle
from run import run


class AqueousMixFillTests(unittest.TestCase):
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
                            "scope": "mass balance and theoretical fill count",
                            "atol": case["atol"],
                            "rtol": case["rtol"],
                        },
                    )
                )

    def test_independent_check_rejects_mass_creation(self):
        case = self.cases[0]
        outputs = {
            "request": case["request"],
            **run({"request": case["request"]}, {}),
        }
        outputs["result"]["residual_mass_g"] += 0.1
        self.assertFalse(structural_check.check(outputs, {}))

    def test_active_fraction_outside_range_fails(self):
        request = json.loads(json.dumps(self.cases[0]["request"]))
        request["ingredients"][0]["active_mass_fraction"] = 1.1
        with self.assertRaises(ValueError):
            run({"request": request}, {})


if __name__ == "__main__":
    unittest.main()
