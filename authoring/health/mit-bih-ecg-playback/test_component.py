"""Small offline qualification tests for the component's declared scope."""

import json
import unittest

import check as structural_check
import oracle
from run import run


class PlaybackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open("cases.json", encoding="utf-8") as cases_file:
            cls.cases = json.load(cases_file)

    def test_fixed_reference_segments(self):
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
                            "scope": "record 100 fixed sample window",
                            "atol": case["atol"],
                            "rtol": case["rtol"],
                        },
                    )
                )

    def test_independent_checks_reject_corruption(self):
        case = self.cases[1]
        outputs = {
            "request": case["request"],
            **run({"request": case["request"]}, {}),
        }
        outputs["result"]["samples"][0]["leads_mV"]["MLII"] += 0.01
        self.assertTrue(structural_check.check(outputs, {}))
        self.assertFalse(
            oracle.check(
                outputs,
                {
                    "reference": case["expected"],
                    "inputs": {"request": case["request"]},
                    "scope": "record 100 fixed sample window",
                    "atol": case["atol"],
                    "rtol": case["rtol"],
                },
            )
        )

    def test_out_of_range_request_fails(self):
        with self.assertRaises(ValueError):
            run(
                {"request": {"record": "100", "start_sample": 650000, "sample_count": 1}},
                {},
            )


if __name__ == "__main__":
    unittest.main()
