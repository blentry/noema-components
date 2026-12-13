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


def _parameters(case):
    return {
        "reference": case["expected"],
        "inputs": {"request": case["request"]},
        "scope": "B1 calibration with independent later B2 holdout",
        "atol": case["atol"],
        "rtol": case["rtol"],
    }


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
                self.assertTrue(oracle.check(outputs, _parameters(case)))
                raw = outputs["result"]["observations"]
                self.assertEqual(raw["sensor_column"], case["request"]["sensor_column"])
                self.assertEqual(len(raw["rows"]), 522)
                self.assertEqual(set(raw["rows"][0]), {"timestamp", "sensor_value", "reference_value"})

    def test_changing_holdout_reference_does_not_change_fitted_model(self):
        case = self.cases[0]
        request = case["request"]
        baseline = calibration.run({"request": request}, {})["result"]
        source_loader = calibration._load_rows
        altered_rows = copy.deepcopy(source_loader())
        for row in altered_rows:
            if request["holdout_start"] <= row["Date"] <= request["holdout_end"]:
                row[request["reference_column"]] = str(float(row[request["reference_column"]]) + 50.0)
        with patch.object(calibration, "_load_rows", return_value=altered_rows):
            altered = calibration.run({"request": request}, {})["result"]
        self.assertEqual(altered["model"], baseline["model"])
        self.assertAlmostEqual(
            altered["holdout"]["bias_prediction_minus_reference"],
            baseline["holdout"]["bias_prediction_minus_reference"] - 50,
        )

    def test_same_fraction_channels_and_actual_training_window(self):
        for device in ("M1", "M3", "N48"):
            for fraction in ("PM10", "PM25"):
                request = dict(
                    self.cases[0]["request"],
                    sensor_column=f"{fraction}_{device}",
                    reference_column=f"{fraction}_SEPA",
                    training_start="2025-08-31 09:00:00",
                    holdout_end="2025-09-09 20:00:00",
                )
                with self.subTest(channel=request["sensor_column"]):
                    output = calibration.run({"request": request}, {})
                    model = output["result"]["model"]
                    self.assertEqual(model["source"]["observation_count"], 24)
                    self.assertEqual(model["source"]["training_start"], request["training_start"])
                    self.assertIn(device, model["object"]["sensor"])
                    self.assertTrue(independent_check.check({"request": request, **output}, {}))

    def test_invalid_calibration_pair(self):
        for change in (
            {"reference_column": "PM10_SEPA"},
            {"sensor_column": "PM25_SEPA"},
            {"sensor_unit": "mg/m³"},
        ):
            request = self.cases[0]["request"] | change
            with self.subTest(change=change), self.assertRaises(ValueError):
                calibration.run({"request": request}, {})

    def test_overlapping_train_and_holdout_windows_fail(self):
        request = dict(self.cases[0]["request"])
        request["holdout_start"] = request["training_end"]
        with self.assertRaises(ValueError):
            calibration.run({"request": request}, {})

    def test_both_checks_reject_missing_model_and_changed_evidence(self):
        case = self.cases[0]
        original = calibration.run({"request": case["request"]}, {})["result"]
        for path, value in (
            (("model",), None),
            (("model", "object", "sensor"), "M3"),
            (("model", "variables", "reference", "unit"), "mg/m³"),
            (("model", "relation"), "sensor = intercept + slope * reference"),
            (("model", "coefficients", "slope"), 1.0),
            (("model", "uncertainty", "coefficient_covariance", "intercept_slope"), 0),
            (("model", "uncertainty", "residual_standard_deviation"), None),
            (("model", "applicability", "sensor_range"), [0, 100]),
            (("model", "source", "csv_sha256"), "wrong"),
            (("holdout_predictions", 0, "prediction"), 0),
            (("observations", "rows", 0, "sensor_value"), 0),
            (("observations", "reference_column"), "PM25_M1"),
        ):
            with self.subTest(path=path):
                result = copy.deepcopy(original)
                target = result
                for key in path[:-1]:
                    target = target[key]
                if value is None:
                    del target[path[-1]]
                else:
                    target[path[-1]] = value
                outputs = {"request": case["request"], "result": result}
                self.assertFalse(independent_check.check(outputs, {}))
                self.assertFalse(oracle.check(outputs, _parameters(case)))

    def test_source_assets_match_manifest(self):
        manifest = json.loads(Path("resources/manifest.json").read_text(encoding="utf-8"))
        for item in manifest["files"]:
            raw = (Path("resources") / item["path"]).read_bytes()
            self.assertEqual(len(raw), item["bytes"])
            self.assertEqual(hashlib.sha256(raw).hexdigest(), item["sha256"])


if __name__ == "__main__":
    unittest.main()
