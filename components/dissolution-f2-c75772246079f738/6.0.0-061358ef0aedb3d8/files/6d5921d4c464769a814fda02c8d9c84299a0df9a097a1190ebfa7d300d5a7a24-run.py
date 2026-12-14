"""Descriptive f2 calculation for matched dissolution profiles."""

from __future__ import annotations

import math


def _validate_profile(name: str, rows, point_count: int) -> list[list[float]]:
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{name} must contain at least one replicate")
    validated = []
    for row in rows:
        if not isinstance(row, list) or len(row) != point_count:
            raise ValueError(f"Each {name} replicate must match the shared time points")
        values = []
        for value in row:
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError("Dissolved percentages must be finite numbers")
            if not 0 <= value <= 100:
                raise ValueError("Dissolved percentages must be between 0 and 100")
            values.append(float(value))
        validated.append(values)
    return validated


def run(inputs: dict, parameters: dict) -> dict:
    del parameters
    request = inputs["request"]
    if not isinstance(request, dict) or set(request) != {
        "time_min", "reference_replicates_percent", "test_replicates_percent"
    }:
        raise ValueError("request must provide shared times and reference/test replicate profiles")

    times = request["time_min"]
    if not isinstance(times, list) or not times:
        raise ValueError("time_min must be a non-empty list")
    validated_times = []
    for time in times:
        if isinstance(time, bool) or not isinstance(time, (int, float)) or not math.isfinite(time):
            raise ValueError("Time points must be finite numbers")
        if time < 0:
            raise ValueError("Time points cannot be negative")
        validated_times.append(float(time))
    if any(later <= earlier for earlier, later in zip(validated_times, validated_times[1:])):
        raise ValueError("Time points must be strictly increasing")

    reference = _validate_profile("reference", request["reference_replicates_percent"], len(times))
    test = _validate_profile("test", request["test_replicates_percent"], len(times))
    reference_mean = [sum(row[index] for row in reference) / len(reference) for index in range(len(times))]
    test_mean = [sum(row[index] for row in test) / len(test) for index in range(len(times))]
    mean_squared_difference = sum(
        (reference_value - test_value) ** 2
        for reference_value, test_value in zip(reference_mean, test_mean, strict=True)
    ) / len(times)
    f2 = 50.0 * math.log10(100.0 / math.sqrt(1.0 + mean_squared_difference))

    return {
        "result": {
            "time_min": validated_times,
            "reference_mean_percent": reference_mean,
            "test_mean_percent": test_mean,
            "mean_squared_difference_percent_squared": mean_squared_difference,
            "f2": f2,
            "replicate_counts": {"reference": len(reference), "test": len(test)},
            "interpretation": "calculation_only",
        }
    }
