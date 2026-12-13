"""Compare a policy result with independently supplied numeric references."""

import math


def _matches(actual, expected, atol, rtol):
    if isinstance(expected, bool) or expected is None or isinstance(expected, str):
        return type(actual) is type(expected) and actual == expected
    if isinstance(expected, (int, float)):
        return (
            isinstance(actual, (int, float))
            and not isinstance(actual, bool)
            and math.isfinite(float(actual))
            and math.isclose(float(actual), float(expected), abs_tol=atol, rel_tol=rtol)
        )
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(_matches(a, e, atol, rtol) for a, e in zip(actual, expected))
        )
    if isinstance(expected, dict):
        return (
            isinstance(actual, dict)
            and set(actual) >= set(expected)
            and all(_matches(actual[key], value, atol, rtol) for key, value in expected.items())
        )
    return False


def check(outputs, parameters):
    try:
        reference = parameters["reference"]
        inputs = parameters["inputs"]
        scope = parameters["scope"]
        if scope != "proportional heating schedule and BOPTEST command conversion":
            return False
        expected_schedule = reference["schedule"]
        actual_schedule = outputs["result"]["schedule"]
        if len(actual_schedule) != len(expected_schedule):
            return False
        actual_values = [
            {
                "time_s": item["time_s"],
                "setpoint_k": item["controls"]["oveTSet_u"],
                "compressor_fraction": item["controls"]["oveHeaPumY_u"],
                "fan_fraction": item["controls"]["oveFan_u"],
                "pump_fraction": item["controls"]["ovePum_u"],
            }
            for item in actual_schedule
        ]
        return _matches(actual_values, expected_schedule, 1e-9, 1e-9) and bool(inputs["request"]["samples"])
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
