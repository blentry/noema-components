"""Independent CSV, temporal-separation, HAC uncertainty, and holdout audit."""

from __future__ import annotations

import csv
import hashlib
import math
from datetime import datetime, timedelta
from pathlib import Path


_CSV = Path(__file__).resolve().parent / "resources" / "PAQMON_Bor_calibration_dataset_2025.csv"
_CSV_SHA256 = "6538a4da0abfc9c86e4604670a0a497ea2ad6c5f71c45f425a634981668c97b7"


def _dataset_rows() -> list[dict]:
    raw = _CSV.read_bytes()
    if hashlib.sha256(raw).hexdigest() != _CSV_SHA256:
        raise ValueError("Pinned validation dataset digest mismatch")
    rows = list(csv.DictReader(raw.decode("utf-8").splitlines()))
    if len(rows) != 831:
        raise ValueError("Unexpected PAQMON record count")
    return rows


def _time(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%d %H:%M:%S")


def _window(rows: list[dict], start: str, end: str, sensor_column: str, reference_column: str) -> list[dict]:
    left, right = _time(start), _time(end)
    selected = [row for row in rows if left <= _time(row["Date"]) <= right]
    if len(selected) < 3 or any(
        _time(after["Date"]) - _time(before["Date"]) != timedelta(hours=1)
        for before, after in zip(selected, selected[1:])
    ):
        raise ValueError("Calibration windows must be uninterrupted hourly sequences")
    for row in selected:
        if not math.isfinite(float(row[sensor_column])) or not math.isfinite(float(row[reference_column])):
            raise ValueError("Non-finite calibration measurement")
    return selected


def _inverse_gram(count: int, mean_x: float, centered_squares: float) -> tuple[float, float, float]:
    return (
        1.0 / count + mean_x * mean_x / centered_squares,
        -mean_x / centered_squares,
        1.0 / centered_squares,
    )


def _matrix_product_2(left: tuple[float, float, float], middle: tuple[float, float, float], right: tuple[float, float, float]) -> tuple[float, float, float]:
    l00, l01, l11 = left
    m00, m01, m11 = middle
    r00, r01, r11 = right
    p00 = l00 * m00 + l01 * m01
    p01 = l00 * m01 + l01 * m11
    p10 = l01 * m00 + l11 * m01
    p11 = l01 * m01 + l11 * m11
    return (
        p00 * r00 + p01 * r01,
        p00 * r01 + p01 * r11,
        p10 * r01 + p11 * r11,
    )


def _audit_training(x: list[float], y: list[float]) -> dict:
    n = len(x)
    xbar = sum(x) / n
    ybar = sum(y) / n
    sxx = sum((value - xbar) ** 2 for value in x)
    if sxx <= 0:
        raise ValueError("Training sensor data have no variation")
    b1 = sum((a - xbar) * (b - ybar) for a, b in zip(x, y, strict=True)) / sxx
    b0 = ybar - b1 * xbar
    residuals = [actual - (b0 + b1 * value) for value, actual in zip(x, y, strict=True)]
    residual_variance = sum(error * error for error in residuals) / (n - 2)
    residual_sd = math.sqrt(residual_variance)

    scores = [(error, value * error) for error, value in zip(residuals, x, strict=True)]
    q00 = sum(a * a for a, _ in scores)
    q01 = sum(a * b for a, b in scores)
    q11 = sum(b * b for _, b in scores)
    lag_limit = min(24, n - 1)
    for lag in range(1, lag_limit + 1):
        bartlett = (25.0 - lag) / 25.0
        g00 = sum(scores[j][0] * scores[j - lag][0] for j in range(lag, n))
        g01 = sum(scores[j][0] * scores[j - lag][1] for j in range(lag, n))
        g10 = sum(scores[j][1] * scores[j - lag][0] for j in range(lag, n))
        g11 = sum(scores[j][1] * scores[j - lag][1] for j in range(lag, n))
        q00 += 2 * bartlett * g00
        q01 += bartlett * (g01 + g10)
        q11 += 2 * bartlett * g11

    bread = _inverse_gram(n, xbar, sxx)
    covariance = _matrix_product_2(bread, (q00, q01, q11), bread)
    adjustment = n / (n - 2.0)
    covariance = tuple(adjustment * element for element in covariance)
    if covariance[0] < 0 or covariance[2] < 0:
        raise ValueError("HAC covariance is not positive on the coefficient diagonal")
    return {
        "intercept": b0,
        "slope": b1,
        "xbar": xbar,
        "sxx": sxx,
        "residual_sd": residual_sd,
        "covariance": covariance,
    }


def check(outputs: dict, parameters: dict) -> bool:
    del parameters
    try:
        request = outputs["request"]
        result = outputs["result"]
        if not request["training_end"] < request["holdout_start"]:
            return False
        if request["sensor_unit"] != "µg/m³" or request["reference_unit"] != "µg/m³":
            return False
        rows = _dataset_rows()
        training = _window(rows, request["training_start"], request["training_end"], request["sensor_column"], request["reference_column"])
        holdout = _window(rows, request["holdout_start"], request["holdout_end"], request["sensor_column"], request["reference_column"])
        if _time(training[-1]["Date"]) >= _time(holdout[0]["Date"]):
            return False

        xs = [float(row[request["sensor_column"]]) for row in training]
        ys = [float(row[request["reference_column"]]) for row in training]
        calibration = _audit_training(xs, ys)
        train_result = result["training"]
        holdout_result = result["holdout"]
        if result["model"] != "reference = intercept + slope * sensor":
            return False
        if result["source"] != "Zenodo 10.5281/zenodo.23077840, PAQMON Bor 2025 hourly collocation measurements":
            return False
        if result["sensor_column"] != request["sensor_column"] or result["reference_column"] != request["reference_column"]:
            return False
        if train_result["start"] != training[0]["Date"] or train_result["end"] != training[-1]["Date"]:
            return False
        if train_result["observation_count"] != len(training) or train_result["sensor_range"] != [min(xs), max(xs)]:
            return False

        def close(actual, expected):
            return isinstance(actual, (int, float)) and not isinstance(actual, bool) and math.isfinite(actual) and math.isclose(actual, expected, rel_tol=2e-10, abs_tol=2e-10)

        covariance = calibration["covariance"]
        if not close(train_result["intercept"], calibration["intercept"]):
            return False
        if not close(train_result["slope"], calibration["slope"]):
            return False
        if train_result["hac_lag_hours"] != 24:
            return False
        if not close(train_result["hac_coefficient_standard_errors"]["intercept"], math.sqrt(covariance[0])):
            return False
        if not close(train_result["hac_coefficient_standard_errors"]["slope"], math.sqrt(covariance[2])):
            return False
        if not close(train_result["residual_standard_deviation"], calibration["residual_sd"]):
            return False

        errors = []
        covered = 0
        expected_predictions = []
        for row in holdout:
            sensor_value = float(row[request["sensor_column"]])
            reference_value = float(row[request["reference_column"]])
            estimate = calibration["intercept"] + calibration["slope"] * sensor_value
            v0, v01, v1 = covariance
            mean_variance = v0 + 2 * sensor_value * v01 + sensor_value * sensor_value * v1
            predictive_sd = math.sqrt(mean_variance + calibration["residual_sd"] ** 2)
            error = estimate - reference_value
            errors.append(error)
            half_width = 1.96 * predictive_sd
            inside = abs(error) <= half_width
            if inside:
                covered += 1
            expected_predictions.append(
                {
                    "timestamp": row["Date"],
                    "sensor_value": sensor_value,
                    "reference_value": reference_value,
                    "prediction": estimate,
                    "prediction_standard_error": predictive_sd,
                    "prediction_interval_lower": estimate - half_width,
                    "prediction_interval_upper": estimate + half_width,
                    "covered": inside,
                }
            )
        n_holdout = len(holdout)
        bias = sum(errors) / n_holdout
        mae = sum(abs(value) for value in errors) / n_holdout
        rmse = math.sqrt(sum(value * value for value in errors) / n_holdout)
        max_error = max(abs(value) for value in errors)
        if holdout_result["start"] != holdout[0]["Date"] or holdout_result["end"] != holdout[-1]["Date"]:
            return False
        if holdout_result["observation_count"] != n_holdout:
            return False
        actual_predictions = result["holdout_predictions"]
        if len(actual_predictions) != len(expected_predictions):
            return False
        for actual, expected in zip(actual_predictions, expected_predictions, strict=True):
            if actual["timestamp"] != expected["timestamp"]:
                return False
            for field in (
                "sensor_value", "reference_value", "prediction",
                "prediction_standard_error", "prediction_interval_lower", "prediction_interval_upper",
            ):
                if not close(actual[field], expected[field]):
                    return False
            if actual["covered"] != expected["covered"]:
                return False
        for name, expected in (
            ("bias_prediction_minus_reference", bias),
            ("mae", mae),
            ("rmse", rmse),
            ("maximum_absolute_error", max_error),
        ):
            if not close(holdout_result[name], expected):
                return False
        interval = holdout_result["prediction_interval"]
        return (
            interval["method"] == "HAC coefficient covariance plus training residual variance; normal 1.96 multiplier"
            and interval["nominal_coverage"] == 0.95
            and interval["covered_observations"] == covered
            and interval["coverage_denominator"] == n_holdout
            and close(interval["empirical_coverage"], covered / n_holdout)
            and result["interpretation"] == "offline_temporal_holdout_method_test_only"
        )
    except (KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError):
        return False
