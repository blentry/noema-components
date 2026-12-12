"""Compare service tiers and route assignments to fixed small-network optima."""

from __future__ import annotations

import math
from typing import Any


def check(outputs: dict[str, Any], parameters: dict[str, Any]) -> bool:
    try:
        if (
            parameters.get("scope")
            != "lexicographic water-allocation reference network"
        ):
            return False
        if outputs["request"] != parameters["inputs"]["request"]:
            return False
        result = outputs["result"]
        reference = parameters["reference"]
        atol = float(parameters.get("atol", 1e-7))
        rtol = float(parameters.get("rtol", 1e-9))
        for priority, expected in reference["priority_service_m3"].items():
            if not math.isclose(
                result["priority_service_m3"][priority],
                expected,
                abs_tol=atol,
                rel_tol=rtol,
            ):
                return False
        if not math.isclose(
            result["total_cost"], reference["total_cost"], abs_tol=atol, rel_tol=rtol
        ):
            return False
        flow = {row["route"]: row["allocated_m3"] for row in result["allocations"]}
        return all(
            math.isclose(flow[key], value, abs_tol=atol, rel_tol=rtol)
            for key, value in reference["allocations_m3"].items()
        )
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
