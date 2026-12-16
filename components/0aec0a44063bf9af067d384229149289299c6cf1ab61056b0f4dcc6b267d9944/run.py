"""Fit a temporal calibration model and score a separate future holdout block."""

from __future__ import annotations

import csv
import hashlib
import math
from datetime import datetime, timedelta
from itertools import pairwise
from pathlib import Path

_CSV = Path(__file__).resolve().parent / "resources" / "PAQMON_Bor_calibration_dataset_2025.csv"
_CSV_SHA256 = "6538a4da0abfc9c86e4604670a0a497ea2ad6c5f71c45f425a634981668c97b7"
_HAC_LAG_HOURS = 24
_NORMAL_95_FACTOR = 1.96


def _load_rows() -> list[dict]:
    payload = _CSV.read_bytes()
    if hashlib.sha256(payload).hexdigest() != _CSV_SHA256:
        raise ValueError("Pinned PAQMON calibration data digest mismatch")
    rows = list(csv.DictReader(payload.decode("utf-8").splitlines()))
    if len(rows) != 831:
        raise ValueError("Pinned PAQMON dataset must contain 831 hourly observations")
    return rows


def _parse_time(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")


def _select(rows: list[dict], start: str, end: str, sensor: str, reference: str) -> list[dict]:
    beginning = _parse_time(start)
    ending = _parse_time(end)
    if beginning > ending:
        raise ValueError("Window start must not follow its end")
    selected = [row for row in rows if beginning <= _parse_time(row["Date"]) <= ending]
    if len(selected) < 3:
        raise ValueError("Each calibration and holdout window must contain at least three observations")
    for earlier, later in pairwise(selected):
        if _parse_time(later["Date"]) - _parse_time(earlier["Date"]) != timedelta(hours=1):
            raise ValueError("Selected windows must contain uninterrupted hourly observations")
    for row in selected:
        for column in (sensor, reference):
            try:
                value = float(row[column])
            except (KeyError, TypeError, ValueError) as error:
                raise ValueError(f"Missing or invalid dataset column {column!r}") from error
            if not math.isfinite(value):
                raise ValueError(f"Non-finite dataset value in column {column!r}")
    return selected


def _fit_hac(sensor_values: list[float], reference_values: list[float]) -> dict:
    count = len(sensor_values)
    mean_x = sum(sensor_values) / count
    mean_y = sum(reference_values) / count
    sxx = sum((value - mean_x) ** 2 for value in sensor_values)
    if sxx <= 0 or not math.isfinite(sxx):
        raise ValueError("Training sensor values must have finite nonzero spread")
    slope = sum(
        (x - mean_x) * (y - mean_y)
        for x, y in zip(sensor_values, reference_values, strict=True)
    ) / sxx
    intercept = mean_y - slope * mean_x
    residuals = [
        y - (intercept + slope * x)
        for x, y in zip(sensor_values, reference_values, strict=True)
    ]
    residual_variance = sum(error * error for error in residuals) / (count - 2)
    residual_sd = math.sqrt(residual_variance)

    # Newey-West sandwich covariance with Bartlett weights and a fixed 24-hour lag.
    scores = [(error, x * error) for x, error in zip(sensor_values, residuals, strict=True)]
    meat00 = sum(score[0] * score[0] for score in scores)
    meat01 = sum(score[0] * score[1] for score in scores)
    meat11 = sum(score[1] * score[1] for score in scores)
    for lag in range(1, min(_HAC_LAG_HOURS, count - 1) + 1):
        weight = 1.0 - lag / (_HAC_LAG_HOURS + 1.0)
        gamma00 = sum(scores[i][0] * scores[i - lag][0] for i in range(lag, count))
        gamma01 = sum(scores[i][0] * scores[i - lag][1] for i in range(lag, count))
        gamma10 = sum(scores[i][1] * scores[i - lag][0] for i in range(lag, count))
        gamma11 = sum(scores[i][1] * scores[i - lag][1] for i in range(lag, count))
        meat00 += 2.0 * weight * gamma00
        meat01 += weight * (gamma01 + gamma10)
        meat11 += 2.0 * weight * gamma11

    bread00 = 1.0 / count + mean_x * mean_x / sxx
    bread01 = -mean_x / sxx
    bread11 = 1.0 / sxx
    covariance00 = bread00 * bread00 * meat00 + 2.0 * bread00 * bread01 * meat01 + bread01 * bread01 * meat11
    covariance01 = (
        bread00 * bread01 * meat00
        + (bread00 * bread11 + bread01 * bread01) * meat01
        + bread01 * bread11 * meat11
    )
    covariance11 = bread01 * bread01 * meat00 + 2.0 * bread01 * bread11 * meat01 + bread11 * bread11 * meat11
    correction = count / (count - 2.0)
    covariance00 *= correction
    covariance01 *= correction
    covariance11 *= correction
    if min(covariance00, covariance11) < 0 or not all(
        math.isfinite(value)
        for value in (intercept, slope, residual_sd, covariance00, covariance01, covariance11)
    ):
        raise ValueError("Calibration fit produced invalid covariance or coefficients")

    return {
        "coefficients": {"intercept": intercept, "slope": slope},
        "uncertainty": {
            "method": "Newey-West HAC, Bartlett, n/(n-2)",
            "lag_hours": _HAC_LAG_HOURS,
            "coefficient_covariance": {
                "intercept_intercept": covariance00,
                "intercept_slope": covariance01,
                "slope_slope": covariance11,
            },
            "residual_standard_deviation": residual_sd,
        },
    }


def _model(training: list[dict], sensor: str, reference: str) -> dict:
    fraction, device = sensor.split("_")
    x = [float(row[sensor]) for row in training]
    y = [float(row[reference]) for row in training]
    return {
        "object": {
            "site": "AQMS Bor Institute IRM",
            "sensor": f"PAQMON 1.0 {device} (NOVA SDS011)",
            "reference": "GRIMM EDM180",
            "fraction": {"PM25": "PM2.5", "PM10": "PM10"}[fraction],
        },
        "variables": {
            "sensor": {"column": sensor, "unit": "µg/m³"},
            "reference": {"column": reference, "unit": "µg/m³"},
            "intercept": {"unit": "µg/m³"},
            "slope": {"unit": "1"},
        },
        "relation": "reference = intercept + slope * sensor",
        **_fit_hac(x, y),
        "applicability": {
            "sampling_interval_hours": 1,
            "sensor_range": [min(x), max(x)],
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


def _validate_request(request: dict) -> None:
    expected = {
        "training_start", "training_end", "holdout_start", "holdout_end",
        "sensor_column", "reference_column", "sensor_unit", "reference_unit",
    }
    if not isinstance(request, dict) or set(request) != expected:
        raise ValueError("request must provide separated time windows, dataset columns, and units")
    training_start = _parse_time(request["training_start"])
    training_end = _parse_time(request["training_end"])
    holdout_start = _parse_time(request["holdout_start"])
    holdout_end = _parse_time(request["holdout_end"])
    if not (training_start <= training_end < holdout_start <= holdout_end):
        raise ValueError("Training and holdout windows must be chronological and non-overlapping")
    pairs = {
        f"{fraction}_{device}": f"{fraction}_SEPA"
        for fraction in ("PM10", "PM25") for device in ("M1", "M3", "N48")
    }
    sensor = request["sensor_column"]
    if not isinstance(sensor, str) or sensor not in pairs or pairs[sensor] != request["reference_column"]:
        raise ValueError("Pair a raw PAQMON channel with the same GRIMM particle fraction")
    for field in ("sensor_unit", "reference_unit"):
        if request[field] != "µg/m³":
            raise ValueError("PAQMON concentration columns use µg/m³")


def run(inputs: dict, parameters: dict) -> dict:
    del parameters
    request = inputs["request"]
    _validate_request(request)
    rows = _load_rows()
    sensor_column = request["sensor_column"]
    reference_column = request["reference_column"]
    training = _select(rows, request["training_start"], request["training_end"], sensor_column, reference_column)
    holdout = _select(rows, request["holdout_start"], request["holdout_end"], sensor_column, reference_column)
    if _parse_time(training[-1]["Date"]) >= _parse_time(holdout[0]["Date"]):
        raise ValueError("Training rows must precede every holdout row")

    model = _model(training, sensor_column, reference_column)
    coefficients = model["coefficients"]
    uncertainty = model["uncertainty"]
    covariance = uncertainty["coefficient_covariance"]
    residual_variance = uncertainty["residual_standard_deviation"] ** 2
    errors = []
    covered = 0
    holdout_predictions = []
    for row in holdout:
        sensor_value = float(row[sensor_column])
        reference_value = float(row[reference_column])
        prediction = coefficients["intercept"] + coefficients["slope"] * sensor_value
        prediction_se = math.sqrt(
            covariance["intercept_intercept"]
            + 2 * sensor_value * covariance["intercept_slope"]
            + sensor_value**2 * covariance["slope_slope"]
            + residual_variance
        )
        half_width = _NORMAL_95_FACTOR * prediction_se
        error = prediction - reference_value
        errors.append(error)
        inside = abs(error) <= half_width
        covered += inside
        holdout_predictions.append(
            {
                "timestamp": row["Date"],
                "sensor_value": sensor_value,
                "reference_value": reference_value,
                "prediction": prediction,
                "prediction_standard_error": prediction_se,
                "prediction_interval_lower": prediction - half_width,
                "prediction_interval_upper": prediction + half_width,
                "covered": inside,
            }
        )
    count = len(errors)
    return {
        "result": {
            "model": model,
            "observations": {
                "sensor_column": sensor_column,
                "reference_column": reference_column,
                "unit": request["sensor_unit"],
                "csv_sha256": _CSV_SHA256,
                "rows": [
                    {k: row[k] for k in ("timestamp", "sensor_value", "reference_value")}
                    for row in holdout_predictions
                ],
            },
            "hac_coefficient_standard_errors": {
                "intercept": math.sqrt(covariance["intercept_intercept"]),
                "slope": math.sqrt(covariance["slope_slope"]),
            },
            "holdout": {
                "start": holdout[0]["Date"],
                "end": holdout[-1]["Date"],
                "observation_count": count,
                "bias_prediction_minus_reference": sum(errors) / count,
                "mae": sum(abs(error) for error in errors) / count,
                "rmse": math.sqrt(sum(error * error for error in errors) / count),
                "maximum_absolute_error": max(abs(error) for error in errors),
                "prediction_interval": {
                    "method": "HAC coefficient covariance plus training residual variance; normal 1.96 multiplier",
                    "nominal_coverage": 0.95,
                    "empirical_coverage": covered / count,
                    "covered_observations": covered,
                    "coverage_denominator": count,
                },
            },
            "holdout_predictions": holdout_predictions,
        }
    }
