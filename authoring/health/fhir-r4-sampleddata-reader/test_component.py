"""Offline tests for FHIR R4 SampledData parsing and value reconstruction."""

import json
import unittest

import check as structural_check
import oracle
from run import run


class FhirSampledDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open("cases.json", encoding="utf-8") as cases_file:
            cls.cases = json.load(cases_file)

    def test_fixed_reference_windows(self):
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
                            "scope": "FHIR R4 SampledData window decode",
                            "atol": case["atol"],
                            "rtol": case["rtol"],
                        },
                    )
                )

    def test_bad_interlaced_length_fails(self):
        request = {
            "observation": {
                "resourceType": "Observation",
                "status": "final",
                "code": {"text": "test"},
                "component": [
                    {
                        "code": {"text": "channel"},
                        "valueSampledData": {
                            "origin": {"value": 0},
                            "period": 1,
                            "dimensions": 2,
                            "data": "1 2 3",
                        },
                    }
                ],
            },
            "start_sample": 0,
            "sample_count": 1,
        }
        with self.assertRaises(ValueError):
            run({"request": request}, {})

    def test_nonconformant_sample_separator_fails(self):
        request = {
            "observation": {
                "resourceType": "Observation",
                "status": "final",
                "code": {"text": "test"},
                "component": [
                    {
                        "code": {"text": "channel"},
                        "valueSampledData": {
                            "origin": {"value": 0},
                            "period": 1,
                            "dimensions": 1,
                            "data": "1  2",
                        },
                    }
                ],
            },
            "start_sample": 0,
            "sample_count": 1,
        }
        with self.assertRaises(ValueError):
            run({"request": request}, {})

    def test_exponential_sample_token_fails(self):
        request = {
            "observation": {
                "resourceType": "Observation",
                "status": "final",
                "code": {"text": "test"},
                "component": [
                    {
                        "code": {"text": "channel"},
                        "valueSampledData": {
                            "origin": {"value": 0},
                            "period": 1,
                            "dimensions": 1,
                            "data": "1e2",
                        },
                    }
                ],
            },
            "start_sample": 0,
            "sample_count": 1,
        }
        with self.assertRaises(ValueError):
            run({"request": request}, {})

    def test_oracle_rejects_altered_decoded_value(self):
        case = self.cases[0]
        outputs = {
            "request": case["request"],
            **run({"request": case["request"]}, {}),
        }
        outputs["result"]["components"][0]["samples"][0]["values"][0]["value"] += 1
        self.assertFalse(
            oracle.check(
                outputs,
                {
                    "reference": case["expected"],
                    "inputs": {"request": case["request"]},
                    "scope": "FHIR R4 SampledData window decode",
                    "atol": case["atol"],
                    "rtol": case["rtol"],
                },
            )
        )


if __name__ == "__main__":
    unittest.main()
