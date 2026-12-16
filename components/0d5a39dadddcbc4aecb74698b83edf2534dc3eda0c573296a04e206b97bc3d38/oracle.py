"""Case-reference checker that does not execute the component implementation."""

from __future__ import annotations

import math


def check(outputs: dict, parameters: dict) -> bool:
    reference = parameters["reference"]
    scope = parameters["scope"]
    inputs = parameters["inputs"]
    if scope != "ctms-dc-motor-speed-loop":
        return False
    if outputs.get("request") != inputs.get("request"):
        return False
    result = outputs.get("result", {})
    for name, expected in reference.items():
        actual = result.get(name)
        if expected is None or actual is None:
            if actual is not expected:
                return False
        elif not math.isclose(
            float(actual),
            float(expected),
            rel_tol=float(parameters.get("rtol", 1e-5)),
            abs_tol=float(parameters.get("atol", 1e-8)),
        ):
            return False
    return True
