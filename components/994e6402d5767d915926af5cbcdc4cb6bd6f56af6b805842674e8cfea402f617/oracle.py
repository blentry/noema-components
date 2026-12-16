"""Compare all reported fields and the original request with a frozen case."""

import math


def _equal(actual, expected, atol, rtol):
    if isinstance(expected, dict):
        return (
            isinstance(actual, dict)
            and actual.keys() == expected.keys()
            and all(_equal(actual[key], value, atol, rtol) for key, value in expected.items())
        )
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(_equal(a, b, atol, rtol) for a, b in zip(actual, expected))
        )
    if type(expected) is float:
        return (
            type(actual) in (int, float)
            and math.isfinite(actual)
            and math.isclose(actual, expected, abs_tol=atol, rel_tol=rtol)
        )
    return type(actual) is type(expected) and actual == expected


def check(outputs, parameters):
    try:
        atol = float(parameters.get("atol", 1e-11))
        rtol = float(parameters.get("rtol", 1e-11))
        reference = parameters["reference"]
        return (
            isinstance(reference, dict)
            and bool(reference)
            and all(math.isfinite(t) and t >= 0 for t in (atol, rtol))
            and _equal(outputs["request"], parameters["inputs"]["request"], 0, 0)
            and _equal(outputs["result"], reference, atol, rtol)
        )
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
