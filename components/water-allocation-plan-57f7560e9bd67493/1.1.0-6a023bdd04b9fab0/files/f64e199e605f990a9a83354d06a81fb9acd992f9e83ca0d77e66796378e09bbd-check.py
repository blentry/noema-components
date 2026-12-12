"""Check source and route capacities, demand totals, priority totals, and cost."""

from __future__ import annotations

import math
from typing import Any


def check(outputs: dict[str, Any], parameters: dict[str, Any]) -> bool:
    try:
        request, result = outputs["request"], outputs["result"]
        sources = {row["id"]: row for row in request["sources"]}
        demands = {row["id"]: row for row in request["demands"]}
        routes = {row["id"]: row for row in request["routes"]}
        allocations = result["allocations"]
        if len(allocations) != len(routes) or {
            row["route"] for row in allocations
        } != set(routes):
            return False
        atol = float(parameters.get("atol", 1e-7))
        rtol = float(parameters.get("rtol", 1e-9))
        source_total = {key: 0.0 for key in sources}
        demand_total = {key: 0.0 for key in demands}
        cost = 0.0
        for row in allocations:
            route = routes[row["route"]]
            volume = float(row["allocated_m3"])
            if row["source"] != route["source"] or row["demand"] != route["demand"]:
                return False
            if (
                not math.isfinite(volume)
                or volume < -atol
                or volume > float(route["capacity_m3"]) + atol
            ):
                return False
            expected_unit_cost = float(sources[row["source"]]["unit_cost"]) + float(
                route["unit_cost"]
            )
            if not math.isclose(
                float(row["unit_cost"]), expected_unit_cost, abs_tol=atol, rel_tol=rtol
            ):
                return False
            source_total[row["source"]] += volume
            demand_total[row["demand"]] += volume
            cost += volume * expected_unit_cost
        for source, volume in source_total.items():
            if volume > float(sources[source]["available_m3"]) + atol:
                return False
        demand_results = {row["id"]: row for row in result["demands"]}
        if set(demand_results) != set(demands):
            return False
        for demand, definition in demands.items():
            row = demand_results[demand]
            requested = float(definition["requested_m3"])
            allocated = demand_total[demand]
            if (
                allocated > requested + atol
                or row["priority"] != definition["priority"]
            ):
                return False
            if not math.isclose(
                float(row["allocated_m3"]), allocated, abs_tol=atol, rel_tol=rtol
            ):
                return False
            if not math.isclose(
                float(row["unmet_m3"]),
                requested - allocated,
                abs_tol=atol,
                rel_tol=rtol,
            ):
                return False
        priority_total = {
            str(priority): sum(
                volume
                for demand, volume in demand_total.items()
                if demands[demand]["priority"] == priority
            )
            for priority in sorted({row["priority"] for row in demands.values()})
        }
        if set(result["priority_service_m3"]) != set(priority_total):
            return False
        if any(
            not math.isclose(
                float(result["priority_service_m3"][key]),
                value,
                abs_tol=atol,
                rel_tol=rtol,
            )
            for key, value in priority_total.items()
        ):
            return False
        return math.isclose(
            float(result["total_cost"]), cost, abs_tol=atol, rel_tol=rtol
        )
    except (KeyError, TypeError, ValueError, IndexError, OverflowError):
        return False
