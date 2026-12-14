"""Assess the unrounded active cost against an inclusive ceiling."""

import math


def run(inputs, parameters):
    cost = inputs["bill"]["value"]["active_cost"]
    limit = inputs["request"]["max_active_cost"]
    if not all(type(v) in (int, float) and math.isfinite(v) for v in (cost, limit)):
        raise ValueError("Expected a finite bill and ceiling in the same currency")
    return {"result": {
        "active_cost": cost,
        "max_active_cost": limit,
        "headroom": limit - cost,
        "decision": {
            "verdict": "pass" if cost <= limit else "fail",
            "basis": "Unrounded active import cost net of export credit <= max_active_cost",
        },
    }}
