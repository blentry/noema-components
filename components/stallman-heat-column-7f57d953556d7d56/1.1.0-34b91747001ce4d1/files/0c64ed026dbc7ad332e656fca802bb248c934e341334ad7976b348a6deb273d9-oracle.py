"""Compare analytical profiles to independent reference values."""

from __future__ import annotations

import math
from typing import Any


def check(outputs: dict[str, Any], parameters: dict[str, Any]) -> bool:
    try:
        if parameters.get("scope") != "Stallman analytical profile references":
            return False
        if outputs["request"] != parameters["inputs"]["request"]:
            return False
        result = outputs["result"]
        reference = parameters["reference"]
        atol = float(parameters.get("atol", 1e-8))
        rtol = float(parameters.get("rtol", 1e-8))
        for key, expected in reference.items():
            actual = result[key]
            if isinstance(expected, list):
                if len(actual) != len(expected):
                    return False
                if not all(
                    math.isclose(float(a), float(e), abs_tol=atol, rel_tol=rtol)
                    for a, e in zip(actual, expected)
                ):
                    return False
            elif isinstance(expected, (int, float)):
                if not math.isclose(
                    float(actual), float(expected), abs_tol=atol, rel_tol=rtol
                ):
                    return False
            elif actual != expected:
                return False
        return True
    except (KeyError, TypeError, ValueError, IndexError, OverflowError):
        return False
