"""Offline integration tests with real PAQMON data and independent references."""

import copy
import csv
import hashlib
import json
import runpy
import unittest
from decimal import Decimal as D
from decimal import localcontext
from pathlib import Path

UPSTREAM = Path(__file__).resolve().parents[2] / "health" / "paqmon-holdout-calibration"


def _independent_fit(rows, sensor, reference):
    # Solve the normal equations using determinant ratios, then use Bartlett's
    # moving-window identity instead of evaluating lag pairs in the sandwich.
    x = [D(r[sensor]) for r in rows]
    y = [D(r[reference]) for r in rows]
    n = len(x)
    sx, sy = sum(x), sum(y)
    sxx = sum(t * t for t in x)
    sxy = sum(t * z for t, z in zip(x, y))
    det = n * sxx - sx * sx
    intercept = (sxx * sy - sx * sxy) / det
    slope = (n * sxy - sx * sy) / det
    errors = [z - intercept - t * slope for t, z in zip(x, y)]
    impacts = [(e * (sxx - sx * t) / det, e * (n * t - sx) / det) for e, t in zip(errors, x)]
    windows = [tuple(map(sum, zip(*impacts[max(i - 24, 0) : i + 1]))) for i in range(n + 24)]
    factor = D(n) / ((n - 2) * 25)
    cov00 = factor * sum(a * a for a, b in windows)
    cov11 = factor * sum(b * b for a, b in windows)
    cov01 = factor * sum(a * b for a, b in windows)
    return {
        "coefficients": {"intercept": float(intercept), "slope": float(slope)},
        "sensor_range": [float(min(x)), float(max(x))],
        "coefficient_covariance": {
            "intercept_intercept": float(cov00),
            "intercept_slope": float(cov01),
            "slope_slope": float(cov11),
        },
        "residual_standard_deviation": float((sum(e * e for e in errors) / (n - 2)).sqrt()),
    }


HERE = Path(__file__).resolve().parent
prepare = runpy.run_path(str(HERE / "prepare.py"))["run"]
calibrate = runpy.run_path(str(UPSTREAM / "run.py"))["run"]
check_upstream = runpy.run_path(str(UPSTREAM / "check.py"))["check"]
run = runpy.run_path(str(HERE / "run.py"))["run"]
check = runpy.run_path(str(HERE / "check.py"))["check"]
oracle = runpy.run_path(str(HERE / "oracle.py"))["check"]


def _parameters(case):
    return {
        "inputs": {"request": case["request"]},
        "scope": case["basis"],
        "reference": case["expected"],
        "atol": case["atol"],
        "rtol": case["rtol"],
    }


def _evaluate(request):
    projection = prepare({"request": request}, {})
    parent = calibrate(projection, {})
    if not check_upstream(projection | parent, {}):
        raise AssertionError("PAQMON upstream check failed")
    inputs = _inputs(request, parent["result"])
    return inputs | run(inputs, {})


def _inputs(request, upstream):
    return {"request": request, **{name: upstream[name] for name in ("model", "observations") if name in upstream}}


class InstrumentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
        cls.base = cls.cases[0]["request"]

    def test_replay_all_frozen_cases(self):
        for case in self.cases:
            with self.subTest(case=case["id"]):
                supplied = {"request": case["request"], **case["inputs"]}
                fixed = supplied | run(supplied, {})
                self.assertTrue(check(fixed, {}))
                self.assertTrue(oracle(fixed, _parameters(case)))
                outputs = _evaluate(copy.deepcopy(case["request"]))
                self.assertIs(check(outputs, {}), True)
                self.assertIs(oracle(outputs, _parameters(case)), True)

    def test_reference_coefficients_and_sample_chain_from_csv(self):
        raw = (UPSTREAM / "resources" / "PAQMON_Bor_calibration_dataset_2025.csv").read_bytes()
        rows = list(csv.DictReader(raw.decode("utf-8").splitlines()))
        with localcontext() as ctx:
            ctx.prec = 50
            for case in self.cases:
                result = case["expected"]
                model = result["model"]
                source = model["source"]
                self.assertEqual(source["csv_sha256"], hashlib.sha256(raw).hexdigest())
                self.assertEqual(source["training_start"], rows[0]["Date"])
                self.assertEqual(source["training_end"], rows[308]["Date"])
                self.assertEqual(source["observation_count"], 309)
                sensor = model["variables"]["sensor"]["column"]
                ref = model["variables"]["reference"]["column"]
                fit = _independent_fit(rows[:309], sensor, ref)
                self.assertEqual(model["coefficients"], fit["coefficients"])
                self.assertEqual(model["applicability"]["sensor_range"], fit["sensor_range"])
                for field in ("coefficient_covariance", "residual_standard_deviation"):
                    self.assertEqual(model["uncertainty"][field], fit[field])
                holdout = {row["Date"]: row for row in rows[309:]}
                for sample in result["samples"]:
                    record = holdout[sample["timestamp"]]
                    self.assertEqual(sample["sensor_value"], float(record[sensor]))
                    self.assertEqual(sample["reference_value"], float(record[ref]))

    def test_joint_decision_and_fault_recovery(self):
        cases = {case["id"]: case["expected"] for case in self.cases}
        self.assertEqual(cases["m1-duty-cycle"]["decision"], "pass")
        miss = cases["n48-reference-miss"]
        self.assertEqual(
            (miss["decision"], miss["valid_count"], miss["covered_count"]), ("rejected", 3, 2)
        )
        outside = cases["m1-range"]
        self.assertEqual(outside["decision"], "unknown")
        self.assertIsNone(outside["samples"][-1]["measurement"])
        recovery = cases["m1-pump-adc-recovery"]
        self.assertEqual(recovery["decision"], "rejected")
        stop, clip, recovered = recovery["samples"]
        self.assertEqual(stop["faults"], ["low_flow", "below_resolution"])
        self.assertEqual(clip["faults"], ["adc_overrange"])
        self.assertIsNone(stop["measurement"])
        self.assertIsNone(clip["measurement"])
        self.assertIsNotNone(recovered["measurement"])

    def test_no_reportable_points(self):
        outputs = _evaluate(dict(self.base, drive_v=[0, 0, 0]))
        self.assertTrue(check(outputs, {}))
        result = outputs["result"]
        self.assertIsNone(result["rmse"])
        self.assertEqual((result["valid_count"], result["decision"]), (0, "rejected"))

    def test_periodic_flow_equality_and_initial_transient(self):
        request = dict(self.base, drive_v=[3, 9, 9], on_s_per_min=40, min_flow_l_min=0.9)
        outputs = _evaluate(request)
        self.assertTrue(check(outputs, {}))
        _, transient, steady = outputs["result"]["samples"]
        self.assertIn("low_flow", transient["faults"])
        self.assertAlmostEqual(steady["mean_flow_l_min"], 0.9)
        self.assertEqual(steady["faults"], [])

    def test_analog_thresholds_use_recorded_voltage_and_exact_integer_codes(self):
        request = dict(self.base, on_s_per_min=11, min_flow_l_min=0.1)
        unit = _evaluate(request)["result"]["samples"][1]["integrated_mass_ug"]
        for target, code in ((3.3 / 4096, 1), (1.65, 2048), (3.3, 4095)):
            with self.subTest(voltage=target):
                outputs = _evaluate(dict(request, gain_v_per_ug=target / unit))
                record = outputs["result"]["samples"][1]
                self.assertEqual(record["voltage_v"], target)
                self.assertEqual(record["adc_code"], code)
                self.assertEqual("adc_overrange" in record["faults"], target == 3.3)
                self.assertTrue(check(outputs, {}))
                record["adc_code"] -= 1
                self.assertFalse(check(outputs, {}))

    def test_independent_replay_outside_fixed_cases(self):
        request = dict(
            self.base,
            sensor_column="PM10_N48",
            holdout_start="2025-09-11 16:00:00",
            drive_v=[11, 9.4, 8],
            on_s_per_min=33,
            adc_bits=16,
            u_gain_rel=0,
        )
        outputs = _evaluate(request)
        self.assertTrue(check(outputs, {}))
        point = outputs["result"]["samples"][0]["measurement"]
        self.assertEqual(point["standard_uncertainties"]["gain"], 0)
        self.assertNotEqual(point["decoded"], outputs["result"]["samples"][0]["sensor_value"])

    def test_invalid_requests_and_calibration_mismatch(self):
        projection = prepare({"request": self.base}, {})
        upstream = calibrate(projection, {})["result"]
        for change in (
            {"sensor_column": "PM10_M1"},
            {"holdout_start": "2025-08-19 12:00:00"},
            {"drive_v": [1, 2]},
            {"drive_v": [1, -1, 2]},
            {"gain_v_per_ug": 0},
            {"adc_bits": True},
            {"on_s_per_min": 61},
            {"min_flow_l_min": float("nan")},
            {"u_volume_rel": -0.1},
            {"u_gain_rel": float("inf")},
            {"series_id": ""},
            {"expected": {}},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                run(_inputs(self.base | change, upstream), {})
        upstream["observations"]["rows"].reverse()
        with self.assertRaises(ValueError):
            run(_inputs(self.base, upstream), {})

    def test_detached_model_with_only_raw_observations_from_another_window(self):
        model = calibrate(prepare({"request": self.base}, {}), {})["result"]["model"]
        detached = json.loads(json.dumps(model, allow_nan=False))
        case = next(case for case in self.cases if case["id"] == "m1-range")
        request = case["request"]
        self.assertNotEqual(request["holdout_start"], self.base["holdout_start"])
        raw = [
            {k: row[k] for k in ("timestamp", "sensor_value", "reference_value")}
            for row in case["expected"]["samples"]
        ]
        observations = {
            "sensor_column": "PM25_M1",
            "reference_column": "PM25_SEPA",
            "unit": "µg/m³",
            "csv_sha256": model["source"]["csv_sha256"],
            "rows": raw,
        }
        inputs = {"request": request, "model": detached, "observations": observations}
        output = run(inputs, {})
        self.assertEqual(output["result"]["model"], model)
        self.assertTrue(check(inputs | output, {}))
        self.assertTrue(oracle(inputs | output, _parameters(case)))
        for key, bad in (("sensor_column", "PM10_N48"), ("reference_column", "PM10_SEPA"),
                         ("csv_sha256", "changed"), ("unit", "mg/m³")):
            mixed = dict(inputs, observations=observations | {key: bad})
            with self.subTest(key=key), self.assertRaises(ValueError):
                run(mixed, {})
            self.assertFalse(check(mixed | output, {}))

    def test_missing_or_incompatible_model_fails_even_with_complete_predictions(self):
        original = calibrate(prepare({"request": self.base}, {}), {})["result"]
        for path, value in (
            (("model",), None),
            (("model", "object", "sensor"), "M3"),
            (("model", "variables", "sensor", "unit"), "mg/m³"),
            (("model", "variables", "reference", "column"), "PM10_SEPA"),
            (("model", "relation"), "sensor = intercept + slope * reference"),
            (("model", "source", "training_end"), self.base["holdout_start"]),
            (("model", "source", "csv_sha256"), "stale"),
            (("model", "applicability", "sampling_interval_hours"), True),
            (("model", "applicability", "sensor_range"), [50, 10]),
            (("model", "coefficients", "slope"), None),
            (("model", "coefficients", "intercept"), float("nan")),
            (("model", "uncertainty", "coefficient_covariance", "intercept_slope"), None),
            (("model", "uncertainty", "coefficient_covariance", "intercept_slope"), 2.0),
        ):
            upstream = copy.deepcopy(original)
            target = upstream
            for key in path[:-1]:
                target = target[key]
            if value is None:
                del target[path[-1]]
            else:
                target[path[-1]] = value
            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                run(_inputs(self.base, upstream), {})

    def test_uses_supplied_model_and_keeps_reference_out_of_fit(self):
        upstream = calibrate(prepare({"request": self.base}, {}), {})["result"]
        inputs = _inputs(self.base, upstream)
        first = run(inputs, {})["result"]["samples"][0]["measurement"]
        inputs["observations"]["rows"][0]["reference_value"] += 50
        changed = run(inputs, {})["result"]["samples"][0]["measurement"]
        self.assertEqual(first["calibrated"], changed["calibrated"])
        self.assertEqual(first["combined_u"], changed["combined_u"])
        self.assertAlmostEqual(changed["error"], first["error"] - 50)
        inputs["observations"]["rows"][0]["reference_value"] -= 50
        upstream["model"]["coefficients"]["intercept"] += 2
        altered = run(inputs, {})
        self.assertAlmostEqual(
            altered["result"]["samples"][0]["measurement"]["calibrated"], first["calibrated"] + 2
        )
        self.assertFalse(check(inputs | altered, {}))
        self.assertFalse(oracle({"request": self.base, **altered}, _parameters(self.cases[0])))

    def test_covariance_and_sensor_range_drive_measurements(self):
        upstream = calibrate(prepare({"request": self.base}, {}), {})["result"]
        inputs = _inputs(self.base, upstream)
        first = run(inputs, {})["result"]["samples"][0]["measurement"]
        covariance = upstream["model"]["uncertainty"]["coefficient_covariance"]
        cross = covariance["intercept_slope"]
        covariance["intercept_slope"] = 0.0
        altered = run(inputs, {})
        point = altered["result"]["samples"][0]["measurement"]
        self.assertEqual(point["calibrated"], first["calibrated"])
        self.assertAlmostEqual(
            point["combined_u"] ** 2 - first["combined_u"] ** 2,
            -2 * first["decoded"] * cross,
        )
        self.assertFalse(check(inputs | altered, {}))
        self.assertFalse(oracle({"request": self.base, **altered}, _parameters(self.cases[0])))
        covariance["intercept_slope"] = cross
        upstream["model"]["applicability"]["sensor_range"][1] = 10
        limited = run(inputs, {})
        self.assertEqual(limited["result"]["decision"], "unknown")
        self.assertIsNone(limited["result"]["samples"][-1]["measurement"])
        self.assertFalse(check(inputs | limited, {}))

    def test_mutation_rejection_by_both_checkers(self):
        case = self.cases[0]
        original = _evaluate(self.base)
        for path, bad in (
            (("model", "source", "csv_sha256"), "stale"),
            (("request_sha256",), "wrong"),
            (("model", "uncertainty", "coefficient_covariance", "intercept_slope"), 0),
            (("decision",), "rejected"),
            (("samples", 0, "timestamp"), "2025-09-10 11:00:00"),
            (("samples", 0, "adc_code"), False),
            (("samples", 1, "voltage_v"), float("nan")),
            (("samples", 1, "reference_value"), -1),
            (("samples", 1, "volume_m3"), 0),
            (("samples", 1, "faults"), ["low_flow"]),
            (("samples", 2, "measurement", "combined_u"), 0),
            (("samples", 2, "measurement", "standard_uncertainties", "adc"), 0),
            (("samples", 0, "measurement", "covered"), 1),
            (("covered_count",), 4),
            (("rmse",), float("inf")),
        ):
            with self.subTest(path=path):
                outputs = copy.deepcopy(original)
                cursor = outputs["result"]
                for key in path[:-1]:
                    cursor = cursor[key]
                cursor[path[-1]] = bad
                self.assertFalse(check(outputs, {}))
                self.assertFalse(oracle(outputs, _parameters(case)))
        original["request"] = dict(self.base, series_id="swapped")
        self.assertFalse(check(original, {}))
        self.assertFalse(oracle(original, _parameters(case)))


if __name__ == "__main__":
    unittest.main()
