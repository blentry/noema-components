"""Independent CSV, temporal-separation, HAC uncertainty, and holdout audit."""

from __future__ import annotations

import csv
import hashlib
import math
from datetime import datetime, timedelta
from itertools import pairwise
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
        for before, after in pairwise(selected)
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
        "residual_sd": residual_sd,
        "covariance": covariance,
    }


def _matches(value, expected):
    if isinstance(expected, dict):
        return (
            isinstance(value, dict)
            and value.keys() == expected.keys()
            and all(_matches(value[key], item) for key, item in expected.items())
        )
    if isinstance(expected, list):
        return (
            isinstance(value, list)
            and len(value) == len(expected)
            and all(_matches(a, b) for a, b in zip(value, expected))
        )
    if type(expected) is float:
        return type(value) in (int, float) and math.isclose(value, expected, rel_tol=2e-10, abs_tol=2e-10)
    return type(value) is type(expected) and value == expected


def check(outputs: dict, parameters: dict) -> bool:
    del parameters
    try:
        request = outputs["request"]
        if _time(request["training_end"]) >= _time(request["holdout_start"]):
            return False
        if request["sensor_unit"] != "µg/m³" or request["reference_unit"] != "µg/m³":
            return False
        sensor, reference = request["sensor_column"], request["reference_column"]
        fraction, device = sensor.split("_")
        if device not in ("M1", "M3", "N48") or reference != fraction + "_SEPA":
            return False
        pollutant = {"PM10": "PM10", "PM25": "PM2.5"}[fraction]
        rows = _dataset_rows()
        training = _window(rows, request["training_start"], request["training_end"], sensor, reference)
        holdout = _window(rows, request["holdout_start"], request["holdout_end"], sensor, reference)
        if _time(training[-1]["Date"]) >= _time(holdout[0]["Date"]):
            return False

        xs = [float(row[sensor]) for row in training]
        ys = [float(row[reference]) for row in training]
        calibration = _audit_training(xs, ys)
        v0, v01, v1 = calibration["covariance"]
        model = {
            "object": {
                "site": "AQMS Bor Institute IRM",
                "sensor": f"PAQMON 1.0 {device} (NOVA SDS011)",
                "reference": "GRIMM EDM180",
                "fraction": pollutant,
            },
            "variables": {
                "sensor": {"column": sensor, "unit": "µg/m³"},
                "reference": {"column": reference, "unit": "µg/m³"},
                "intercept": {"unit": "µg/m³"},
                "slope": {"unit": "1"},
            },
            "relation": "reference = intercept + slope * sensor",
            "coefficients": {"intercept": calibration["intercept"], "slope": calibration["slope"]},
            "uncertainty": {
                "method": "Newey-West HAC, Bartlett, n/(n-2)",
                "lag_hours": 24,
                "coefficient_covariance": {
                    "intercept_intercept": v0, "intercept_slope": v01, "slope_slope": v1,
                },
                "residual_standard_deviation": calibration["residual_sd"],
            },
            "applicability": {
                "sampling_interval_hours": 1,
                "sensor_range": [min(xs), max(xs)],
                "use": "offline_temporal_holdout_method_test_only",
            },
            "source": {
                "doi": "10.5281/zenodo.23077840",
                "csv_sha256": _CSV_SHA256,
                "fit": "ordinary_least_squares",
                "training_start": training[0]["Date"],
                "training_end": training[-1]["Date"],
                "observation_count": len(training),
            },
        }

        errors = []
        covered = 0
        expected_predictions = []
        for row in holdout:
            sensor_value = float(row[sensor])
            reference_value = float(row[reference])
            estimate = calibration["intercept"] + calibration["slope"] * sensor_value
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
        return _matches(outputs["result"], {
            "model": model,
            "observations": {
                "sensor_column": sensor,
                "reference_column": reference,
                "unit": "µg/m³",
                "csv_sha256": _CSV_SHA256,
                "rows": [
                    {"timestamp": row["Date"], "sensor_value": float(row[sensor]),
                     "reference_value": float(row[reference])}
                    for row in holdout
                ],
            },
            "hac_coefficient_standard_errors": {"intercept": math.sqrt(v0), "slope": math.sqrt(v1)},
            "holdout": {
                "start": holdout[0]["Date"],
                "end": holdout[-1]["Date"],
                "observation_count": n_holdout,
                "bias_prediction_minus_reference": bias,
                "mae": mae,
                "rmse": rmse,
                "maximum_absolute_error": max_error,
                "prediction_interval": {
                    "method": "HAC coefficient covariance plus training residual variance; normal 1.96 multiplier",
                    "nominal_coverage": 0.95,
                    "covered_observations": covered,
                    "coverage_denominator": n_holdout,
                    "empirical_coverage": covered / n_holdout,
                },
            },
            "holdout_predictions": expected_predictions,
        })
    except (AttributeError, KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError):
        return False
