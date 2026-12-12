"""Independent fixed-reference oracle for WGS84 geodesic polygon results."""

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
            and all(_matches(a, b, atol, rtol) for a, b in zip(actual, reference))
        )
    if isinstance(reference, dict):
        return isinstance(actual, dict) and all(
            key in actual and _matches(actual[key], value, atol, rtol)
            for key, value in reference.items()
        )
    return False


def check(outputs: dict[str, Any], parameters: dict[str, Any]) -> bool:
    reference, inputs = parameters.get("reference"), parameters.get("inputs")
    if (
        parameters.get("scope") != "wgs84-geodesic-polygon-area"
        or not isinstance(reference, dict)
        or not isinstance(inputs, dict)
    ):
        return False
    if outputs.get("request") != inputs.get("request"):
        return False
    return _matches(
        outputs.get("result"),
        reference,
        float(parameters.get("atol", 1e-5)),
        float(parameters.get("rtol", 1e-10)),
    )
