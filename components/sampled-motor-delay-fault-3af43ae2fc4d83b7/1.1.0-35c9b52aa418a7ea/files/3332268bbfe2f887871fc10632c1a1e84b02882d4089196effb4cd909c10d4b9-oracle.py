"""Compare selected sampled motor outputs with independent fixed cases."""

from __future__ import annotations

import math


def _same(actual, expected, atol: float, rtol: float) -> bool:
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(_same(a, e, atol, rtol) for a, e in zip(actual, expected))
        )
    if isinstance(expected, dict):
        return (
            isinstance(actual, dict)
            and all(key in actual and _same(actual[key], value, atol, rtol)
                    for key, value in expected.items())
        )
    if isinstance(expected, (int, float)) and not isinstance(expected, bool):
        return (
            isinstance(actual, (int, float))
            and not isinstance(actual, bool)
            and math.isclose(actual, expected, abs_tol=atol, rel_tol=rtol)
        )
    return actual == expected


def check(outputs: dict, parameters: dict) -> bool:
    if parameters.get("scope") != "sampled-motor-delay-fault":
        return False
    if outputs.get("request") != parameters.get("inputs", {}).get("request"):
        return False
    return _same(
        outputs.get("result"),
        parameters.get("reference", {}),
        float(parameters.get("atol", 1e-10)),
        float(parameters.get("rtol", 1e-10)),
    )
