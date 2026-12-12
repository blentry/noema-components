"""Independent formula and range checks for the reported dissolution metric."""

from __future__ import annotations

import math


def check(outputs: dict, parameters: dict) -> bool:
    del parameters
    try:
        request = outputs["request"]
        result = outputs["result"]
        times = request["time_min"]
        profiles = (
            request["reference_replicates_percent"],
            request["test_replicates_percent"],
        )
        if result["interpretation"] != "calculation_only":
            return False
        if result["replicate_counts"] != {
            "reference": len(profiles[0]), "test": len(profiles[1])
        }:
            return False
        if result["time_min"] != [float(value) for value in times]:
            return False
        if not times or any(right <= left for left, right in zip(times, times[1:])):
            return False

        means = []
        for rows in profiles:
            if not rows or any(len(row) != len(times) for row in rows):
                return False
            if any(
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or not 0 <= value <= 100
                for row in rows
                for value in row
            ):
                return False
            means.append(
                [sum(row[index] for row in rows) / len(rows) for index in range(len(times))]
            )

        if result["reference_mean_percent"] != means[0] or result["test_mean_percent"] != means[1]:
            return False
        msd = sum((left - right) ** 2 for left, right in zip(*means, strict=True)) / len(times)
        if not math.isclose(
            result["mean_squared_difference_percent_squared"], msd, rel_tol=1e-12, abs_tol=1e-12
        ):
            return False
        expected_f2 = 50.0 * math.log10(100.0 / math.sqrt(1.0 + msd))
        return math.isclose(result["f2"], expected_f2, rel_tol=1e-12, abs_tol=1e-12)
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return False
