"""Compare every field to a fixed, independently integrated reference."""

import math


def _same(actual, expected, atol, rtol):
    if isinstance(expected, dict):
        return isinstance(actual, dict) and actual.keys() == expected.keys() and all(
            _same(actual[k], item, atol, rtol) for k, item in expected.items()
        )
    if isinstance(expected, list):
        return isinstance(actual, list) and len(actual) == len(expected) and all(
            _same(a, b, atol, rtol) for a, b in zip(actual, expected)
        )
    if type(expected) is float:
        return (
            type(actual) in (int, float) and math.isfinite(actual) and math.isfinite(expected)
            and math.isclose(actual, expected, abs_tol=atol, rel_tol=rtol)
        )
    return type(actual) is type(expected) and actual == expected


def check(outputs, parameters):
    try:
        expected = parameters["reference"]
        scope = parameters["scope"]
        fixed = parameters["inputs"]["request"]
        atol, rtol = parameters.get("atol", 1e-9), parameters.get("rtol", 1e-9)
        return (
            isinstance(scope, str) and bool(scope.strip())
            and set(outputs) == {"request", "result"}
            and isinstance(fixed, dict) and bool(fixed.get("scans"))
            and _same(outputs["request"], fixed, 0.0, 0.0)
            and all(type(t) in (float, int) and math.isfinite(t) and t >= 0 for t in (atol, rtol))
            and isinstance(expected, dict)
            and set(expected) == {"control", "plant", "interlock", "telemetry", "assessment"}
            and len(expected["control"]) == len(expected["plant"]) == len(fixed["scans"])
            and _same(outputs["result"], expected, atol, rtol)
        )
    except (KeyError, TypeError, ValueError, OverflowError, AttributeError):
        return False
