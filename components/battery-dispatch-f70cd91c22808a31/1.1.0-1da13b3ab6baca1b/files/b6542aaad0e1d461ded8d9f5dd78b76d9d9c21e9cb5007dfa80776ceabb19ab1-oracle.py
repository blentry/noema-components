"""Case oracle comparing outputs against hand-derived independent references."""

from __future__ import annotations

import math
from typing import Any


def _matches(actual: Any, reference: Any, atol: float, rtol: float) -> bool:
    if isinstance(reference, bool) or reference is None or isinstance(reference, str):
        return actual == reference
    if isinstance(reference, (int, float)):
        return (
            isinstance(actual, (int, float))
            and not isinstance(actual, bool)
            and math.isclose(
                float(actual), float(reference), abs_tol=atol, rel_tol=rtol
            )
        )
    if isinstance(reference, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(reference)
            and all(
                _matches(left, right, atol, rtol)
                for left, right in zip(actual, reference)
            )
        )
    if isinstance(reference, dict):
        return isinstance(actual, dict) and all(
            key in actual and _matches(actual[key], value, atol, rtol)
            for key, value in reference.items()
        )
    return False


def check(outputs: dict[str, Any], parameters: dict[str, Any]) -> bool:
    reference = parameters.get("reference")
    scope = parameters.get("scope")
    inputs = parameters.get("inputs")
    if (
        not isinstance(reference, dict)
        or scope != "battery-dispatch"
        or not isinstance(inputs, dict)
    ):
        return False
    if outputs.get("request") != inputs.get("request"):
        return False
    atol = float(parameters.get("atol", 1e-8))
    rtol = float(parameters.get("rtol", 1e-8))
    return _matches(outputs.get("result"), reference, atol, rtol)
