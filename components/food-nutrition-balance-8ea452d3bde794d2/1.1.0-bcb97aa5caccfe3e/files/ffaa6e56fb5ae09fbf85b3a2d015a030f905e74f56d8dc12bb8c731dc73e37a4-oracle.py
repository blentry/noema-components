"""Compare nutrient results with fixed expected values from the qualification case."""

from __future__ import annotations

import math


def _matches(actual, expected, atol: float, rtol: float) -> bool:
    if isinstance(expected, bool) or expected is None or isinstance(expected, str):
        return type(actual) is type(expected) and actual == expected
    if isinstance(expected, (int, float)):
        return (
            isinstance(actual, (int, float))
            and not isinstance(actual, bool)
            and math.isfinite(actual)
            and math.isclose(actual, expected, rel_tol=rtol, abs_tol=atol)
        )
    if isinstance(expected, list):
        return isinstance(actual, list) and len(actual) == len(expected) and all(
            _matches(left, right, atol, rtol)
            for left, right in zip(actual, expected, strict=True)
        )
    if isinstance(expected, dict):
        return isinstance(actual, dict) and actual.keys() == expected.keys() and all(
            _matches(actual[key], value, atol, rtol) for key, value in expected.items()
        )
    return False


def check(outputs: dict, parameters: dict) -> bool:
    request = parameters["inputs"]["request"]
    return outputs.get("request") == request and _matches(
        outputs.get("result"),
        parameters["reference"],
        float(parameters.get("atol", 0.0)),
        float(parameters.get("rtol", 0.0)),
    )
