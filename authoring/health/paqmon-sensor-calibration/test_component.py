"""Offline tests against real, pinned PAQMON collocation observations."""

import hashlib
import json
import unittest
from pathlib import Path

import check as structural_check
import oracle
from run import run


class PaqmonCalibrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open("cases.json", encoding="utf-8") as cases_file:
            cls.cases = json.load(cases_file)

    def test_real_collocation_reference_cases(self):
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
                            "scope": "PAQMON single-variable collocation regression",
                            "atol": case["atol"],
                            "rtol": case["rtol"],
                        },
                    )
                )

    def test_source_bytes_match_manifest(self):
        manifest = json.loads(Path("resources/manifest.json").read_text(encoding="utf-8"))
        for item in manifest["files"]:
            content = (Path("resources") / item["path"]).read_bytes()
            self.assertEqual(len(content), item["bytes"])
            self.assertEqual(hashlib.sha256(content).hexdigest(), item["sha256"])

    def test_check_rejects_changed_coefficient(self):
        case = self.cases[0]
        outputs = {
            "request": case["request"],
            **run({"request": case["request"]}, {}),
        }
        outputs["result"]["slope"] += 0.01
        self.assertFalse(structural_check.check(outputs, {}))

    def test_mismatched_pairs_fail(self):
        request = dict(self.cases[0]["request"])
        request["reference_values"] = request["reference_values"][:-1]
        with self.assertRaises(ValueError):
            run({"request": request}, {})


if __name__ == "__main__":
    unittest.main()
