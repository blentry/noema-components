"""Compare PGLib case5 AC OPF objective and fixed AC PF solution."""

from __future__ import annotations

import math
from typing import Any


def _matches(actual: Any, expected: Any, atol: float, rtol: float) -> bool:
    if isinstance(expected, (int, float)) and not isinstance(expected, bool):
        return isinstance(actual, (int, float)) and math.isclose(
            float(actual), float(expected), abs_tol=atol, rel_tol=rtol
        )
    if isinstance(expected, dict):
        return isinstance(actual, dict) and all(
            key in actual and _matches(actual[key], value, atol, rtol)
            for key, value in expected.items()
        )
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(
                _matches(left, right, atol, rtol)
                for left, right in zip(actual, expected)
            )
        )
    return actual == expected


def check(outputs: dict[str, Any], parameters: dict[str, Any]) -> bool:
    try:
        if parameters.get("scope") != "PGLib v23.07 case5_pjm AC solve":
            return False
        reference = parameters["reference"]
        request = parameters["inputs"]["request"]
        result = outputs["result"]
        if outputs["request"] != request or result["mode"] != request.get(
            "mode", "opf"
        ):
            return False
        atol = float(parameters.get("atol", 0.2 if result["mode"] == "opf" else 2e-5))
        rtol = float(
            parameters.get("rtol", 0.00002 if result["mode"] == "opf" else 1e-6)
        )
        for key, expected in reference.items():
            if not _matches(result.get(key), expected, atol, rtol):
                return False
        return True
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
