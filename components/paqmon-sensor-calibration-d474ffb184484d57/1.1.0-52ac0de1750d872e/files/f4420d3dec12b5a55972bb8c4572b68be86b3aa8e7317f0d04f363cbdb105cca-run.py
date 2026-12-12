"""Ordinary least-squares sensor calibration and model-based standard errors."""

from __future__ import annotations

import math


def _finite_vector(values, name: str, minimum_length: int) -> list[float]:
    if not isinstance(values, list) or len(values) < minimum_length:
        raise ValueError(f"{name} must be a list with at least {minimum_length} values")
    converted = []
    for value in values:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"{name} values must be finite numbers")
        converted.append(float(value))
    return converted


def run(inputs: dict, parameters: dict) -> dict:
    del parameters
    request = inputs["request"]
    if not isinstance(request, dict) or set(request) != {
        "sensor", "reference", "sensor_unit", "reference_unit", "sensor_values", "reference_values", "predict_at_sensor_values", "source"
    }:
        raise ValueError("request must identify the sensor and reference, units, paired values, prediction points, and source")

    sensor = request["sensor"]
    reference = request["reference"]
    sensor_unit = request["sensor_unit"]
    reference_unit = request["reference_unit"]
    source = request["source"]
    for value, name in (
        (sensor, "sensor"),
        (reference, "reference"),
        (sensor_unit, "sensor_unit"),
        (reference_unit, "reference_unit"),
        (source, "source"),
    ):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name} must be a non-empty string")

    x = _finite_vector(request["sensor_values"], "sensor_values", 3)
    y = _finite_vector(request["reference_values"], "reference_values", 3)
    prediction_points = _finite_vector(request["predict_at_sensor_values"], "predict_at_sensor_values", 0)
    if len(x) != len(y):
        raise ValueError("sensor_values and reference_values must have equal lengths")

    count = len(x)
    mean_x = sum(x) / count
    mean_y = sum(y) / count
    sum_xx = sum((value - mean_x) ** 2 for value in x)
    if sum_xx == 0 or not math.isfinite(sum_xx):
        raise ValueError("Reference values must have a finite non-zero spread")
    sum_xy = sum((x_value - mean_x) * (y_value - mean_y) for x_value, y_value in zip(x, y, strict=True))
    slope = sum_xy / sum_xx
    intercept = mean_y - slope * mean_x
    residuals = [y_value - (intercept + slope * x_value) for x_value, y_value in zip(x, y, strict=True)]
    residual_sum_squares = sum(residual * residual for residual in residuals)
    degrees_of_freedom = count - 2
    residual_variance = residual_sum_squares / degrees_of_freedom
    residual_standard_deviation = math.sqrt(residual_variance)
    slope_standard_error = math.sqrt(residual_variance / sum_xx)
    intercept_standard_error = math.sqrt(residual_variance * (1.0 / count + mean_x * mean_x / sum_xx))
    intercept_slope_covariance = -mean_x * residual_variance / sum_xx
    total_sum_squares = sum((value - mean_y) ** 2 for value in y)
    r_squared = 1.0 - residual_sum_squares / total_sum_squares if total_sum_squares else 1.0

    predictions = []
    for point in prediction_points:
        predicted_y = intercept + slope * point
        mean_response_se = residual_standard_deviation * math.sqrt(
            1.0 / count + (point - mean_x) ** 2 / sum_xx
        )
        new_observation_se = residual_standard_deviation * math.sqrt(
            1.0 + 1.0 / count + (point - mean_x) ** 2 / sum_xx
        )
        predictions.append(
            {
                "sensor_value": point,
                "predicted_reference_value": predicted_y,
                "standard_error_of_mean_response": mean_response_se,
                "standard_error_for_new_observation": new_observation_se,
                "within_calibration_range": min(x) <= point <= max(x),
            }
        )

    return {
        "result": {
            "sensor": sensor,
            "reference": reference,
            "sensor_unit": sensor_unit,
            "reference_unit": reference_unit,
            "source": source,
            "model": "reference_value = intercept + slope * sensor_value",
            "observation_count": count,
            "degrees_of_freedom": degrees_of_freedom,
            "sensor_value_range": [min(x), max(x)],
            "intercept": intercept,
            "slope": slope,
            "coefficient_standard_errors": {
                "intercept": intercept_standard_error,
                "slope": slope_standard_error,
            },
            "coefficient_covariance": {
                "intercept_intercept": intercept_standard_error**2,
                "intercept_slope": intercept_slope_covariance,
                "slope_slope": slope_standard_error**2,
            },
            "residual_standard_deviation": residual_standard_deviation,
            "residual_sum_squares": residual_sum_squares,
            "r_squared": r_squared,
            "predictions": predictions,
            "uncertainty_basis": "ordinary least-squares model standard errors; independent homoscedastic residual assumption; no coverage interval",
        }
    }
