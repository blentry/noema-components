"""Offline qualification tests for the dissolution f2 calculation."""

import json
import unittest

import check as structural_check
import oracle
from run import run


class DissolutionTests(unittest.TestCase):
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
                            "scope": "descriptive f2 calculation",
                            "atol": case["atol"],
                            "rtol": case["rtol"],
                        },
                    )
                )

    def test_formula_check_rejects_changed_result(self):
        case = self.cases[0]
        outputs = {
            "request": case["request"],
            **run({"request": case["request"]}, {}),
        }
        outputs["result"]["f2"] += 1
        self.assertFalse(structural_check.check(outputs, {}))

    def test_non_increasing_times_fail(self):
        with self.assertRaises(ValueError):
            run(
                {
                    "request": {
                        "time_min": [5, 5],
                        "reference_replicates_percent": [[20, 30]],
                        "test_replicates_percent": [[20, 30]],
                    }
                },
                {},
            )


if __name__ == "__main__":
    unittest.main()
