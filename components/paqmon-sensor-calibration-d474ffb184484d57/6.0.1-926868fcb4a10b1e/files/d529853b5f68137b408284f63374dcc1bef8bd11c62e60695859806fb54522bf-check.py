"""Independent regression identity and uncertainty checks."""

from __future__ import annotations

import math


def _close(actual, expected) -> bool:
    return (
        isinstance(actual, (int, float))
        and not isinstance(actual, bool)
        and math.isfinite(actual)
        and math.isclose(actual, expected, rel_tol=2e-11, abs_tol=2e-11)
    )


def check(outputs: dict, parameters: dict) -> bool:
    del parameters
    try:
        request = outputs["request"]
        result = outputs["result"]
        x = request["sensor_values"]
        y = request["reference_values"]
        points = request["predict_at_sensor_values"]
        for field in ("sensor", "reference", "sensor_unit", "reference_unit", "source"):
            if not isinstance(request[field], str) or not request[field].strip():
                return False
        for values in (x, y, points):
            if not isinstance(values, list) or any(
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                for value in values
            ):
                return False
        count = len(x)
        if count < 3 or len(y) != count or len(points) != len(result["predictions"]):
            return False
        if result["observation_count"] != count or result["degrees_of_freedom"] != count - 2:
            return False

        mean_x = sum(x) / count
        mean_y = sum(y) / count
        sxx = sum((value - mean_x) ** 2 for value in x)
        syy = sum((value - mean_y) ** 2 for value in y)
        sxy = sum((left - mean_x) * (right - mean_y) for left, right in zip(x, y, strict=True))
        if not math.isfinite(sxx) or sxx <= 0:
            return False
        slope = sxy / sxx
        intercept = mean_y - slope * mean_x
        residual_ss = sum(
            (observed - (intercept + slope * reference)) ** 2
            for reference, observed in zip(x, y, strict=True)
        )
        variance = residual_ss / (count - 2)
        residual_sd = math.sqrt(variance)
        slope_se = math.sqrt(variance / sxx)
        intercept_se = math.sqrt(variance * (1 / count + mean_x**2 / sxx))
        covariance = -mean_x * variance / sxx
        r_squared = 1 - residual_ss / syy if syy else 1.0

        if result["sensor"] != request["sensor"] or result["reference"] != request["reference"]:
            return False
        if result["sensor_unit"] != request["sensor_unit"] or result["reference_unit"] != request["reference_unit"]:
            return False
        if result["source"] != request["source"]:
            return False
        if result["model"] != "reference_value = intercept + slope * sensor_value":
            return False
        if result["uncertainty_basis"] != (
            "ordinary least-squares model standard errors; independent homoscedastic residual assumption; no coverage interval"
        ):
            return False
        if result["sensor_value_range"] != [min(x), max(x)]:
            return False
        if not all(
            (
                _close(result["intercept"], intercept),
                _close(result["slope"], slope),
                _close(result["residual_sum_squares"], residual_ss),
                _close(result["residual_standard_deviation"], residual_sd),
                _close(result["r_squared"], r_squared),
                _close(result["coefficient_standard_errors"]["intercept"], intercept_se),
                _close(result["coefficient_standard_errors"]["slope"], slope_se),
                _close(result["coefficient_covariance"]["intercept_intercept"], intercept_se**2),
                _close(result["coefficient_covariance"]["intercept_slope"], covariance),
                _close(result["coefficient_covariance"]["slope_slope"], slope_se**2),
            )
        ):
            return False

        predictions = result["predictions"]
        for point, prediction in zip(points, predictions, strict=True):
            mean_se = residual_sd * math.sqrt(1 / count + (point - mean_x) ** 2 / sxx)
            new_observation_se = residual_sd * math.sqrt(1 + 1 / count + (point - mean_x) ** 2 / sxx)
            if prediction["sensor_value"] != point:
                return False
            if not _close(prediction["predicted_reference_value"], intercept + slope * point):
                return False
            if not _close(prediction["standard_error_of_mean_response"], mean_se):
                return False
            if not _close(prediction["standard_error_for_new_observation"], new_observation_se):
                return False
            if prediction["within_calibration_range"] != (min(x) <= point <= max(x)):
                return False
        return True
    except (KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError):
        return False
