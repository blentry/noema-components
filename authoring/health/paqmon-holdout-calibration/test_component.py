"""Reproducible end-to-end temporal calibration and holdout tests."""

import copy
import hashlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import check as independent_check
import oracle
import run as calibration


class HoldoutCalibrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = json.loads(Path("cases.json").read_text(encoding="utf-8"))

    def test_calibration_and_future_holdout_cases(self):
        for case in self.cases:
            with self.subTest(case=case["id"]):
                outputs = {
                    "request": case["request"],
                    **calibration.run({"request": case["request"]}, {}),
                }
                self.assertTrue(independent_check.check(outputs, {}))
                self.assertTrue(
                    oracle.check(
                        outputs,
                        {
                            "reference": case["expected"],
                            "inputs": {"request": case["request"]},
                            "scope": "B1 calibration with independent later B2 holdout",
                            "atol": case["atol"],
                            "rtol": case["rtol"],
                        },
                    )
                )

    def test_changing_holdout_reference_does_not_change_fitted_model(self):
        case = self.cases[0]
        request = case["request"]
        baseline = calibration.run({"request": request}, {})["result"]["training"]
        source_loader = calibration._load_rows
        altered_rows = copy.deepcopy(source_loader())
        for row in altered_rows:
            if request["holdout_start"] <= row["Date"] <= request["holdout_end"]:
                row[request["reference_column"]] = str(float(row[request["reference_column"]]) + 50.0)
        with patch.object(calibration, "_load_rows", return_value=altered_rows):
            altered = calibration.run({"request": request}, {})["result"]["training"]
        self.assertEqual(altered, baseline)

    def test_overlapping_train_and_holdout_windows_fail(self):
        request = dict(self.cases[0]["request"])
        request["holdout_start"] = request["training_end"]
        with self.assertRaises(ValueError):
            calibration.run({"request": request}, {})

    def test_independent_checker_rejects_changed_holdout_prediction(self):
        case = self.cases[0]
        outputs = {
            "request": case["request"],
            **calibration.run({"request": case["request"]}, {}),
        }
        outputs["result"]["holdout_predictions"][0]["prediction"] += 1.0
        self.assertFalse(independent_check.check(outputs, {}))

    def test_source_assets_match_manifest(self):
        manifest = json.loads(Path("resources/manifest.json").read_text(encoding="utf-8"))
        for item in manifest["files"]:
            raw = (Path("resources") / item["path"]).read_bytes()
            self.assertEqual(len(raw), item["bytes"])
            self.assertEqual(hashlib.sha256(raw).hexdigest(), item["sha256"])


if __name__ == "__main__":
    unittest.main()
