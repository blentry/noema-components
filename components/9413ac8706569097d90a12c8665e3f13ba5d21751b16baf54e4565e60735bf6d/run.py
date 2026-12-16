"""Lexicographic priority water allocation followed by minimum cost flow."""

from __future__ import annotations

import math
from typing import Any

from scipy.optimize import linprog


def _number(value: Any, name: str, minimum: float = 0.0) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be numeric")
    number = float(value)
    if not math.isfinite(number) or number < minimum:
        raise ValueError(f"{name} must be finite and at least {minimum}")
    return number


def _read_network(
    request: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    sources, demands, routes = (
        request.get(name) for name in ("sources", "demands", "routes")
    )
    if not all(isinstance(value, list) for value in (sources, demands, routes)):
        raise TypeError("sources, demands, and routes must be lists")
    if not demands:
        raise ValueError("at least one demand is required")
    for name, rows in (("source", sources), ("demand", demands)):
        ids = [row.get("id") for row in rows if isinstance(row, dict)]
        if (
            len(ids) != len(rows)
            or any(not isinstance(value, str) or not value for value in ids)
            or len(set(ids)) != len(ids)
        ):
            raise ValueError(f"each {name} requires a unique non-empty id")
    source_ids = {row["id"] for row in sources}
    demand_ids = {row["id"] for row in demands}
    for source in sources:
        _number(source.get("available_m3"), f"source {source['id']}.available_m3")
        _number(source.get("unit_cost"), f"source {source['id']}.unit_cost")
    for demand in demands:
        _number(demand.get("requested_m3"), f"demand {demand['id']}.requested_m3")
        priority = demand.get("priority")
        if isinstance(priority, bool) or not isinstance(priority, int) or priority < 0:
            raise ValueError(
                f"demand {demand['id']}.priority must be a non-negative integer"
            )
    route_ids = set()
    for index, route in enumerate(routes):
        if not isinstance(route, dict):
            raise TypeError(f"route {index} must be an object")
        route_id = route.get("id")
        if not isinstance(route_id, str) or not route_id or route_id in route_ids:
            raise ValueError("route ids must be unique non-empty strings")
        route_ids.add(route_id)
        if (
            route.get("source") not in source_ids
            or route.get("demand") not in demand_ids
        ):
            raise ValueError(f"route {route_id} references an unknown source or demand")
        _number(route.get("capacity_m3"), f"route {route_id}.capacity_m3")
        _number(route.get("unit_cost"), f"route {route_id}.unit_cost")
    return sources, demands, routes


def run(inputs: dict[str, Any], parameters: dict[str, Any]) -> dict[str, Any]:
    del parameters
    if (
        not isinstance(inputs, dict)
        or set(inputs) != {"request"}
        or not isinstance(inputs["request"], dict)
    ):
        raise ValueError("inputs must contain only request")
    sources, demands, routes = _read_network(inputs["request"])
    if not routes:
        return {
            "result": {
                "allocations": [],
                "demands": [
                    {
                        "id": row["id"],
                        "requested_m3": float(row["requested_m3"]),
                        "allocated_m3": 0.0,
                        "unmet_m3": float(row["requested_m3"]),
                        "priority": row["priority"],
                    }
                    for row in demands
                ],
                "priority_service_m3": {
                    str(level): 0.0
                    for level in sorted({row["priority"] for row in demands})
                },
                "total_cost": 0.0,
            }
        }

    source_indices = {source["id"]: index for index, source in enumerate(sources)}
    demand_indices = {demand["id"]: index for index, demand in enumerate(demands)}
    route_count = len(routes)
    source_rows = []
    source_limits = []
    for source_index, source in enumerate(sources):
        source_rows.append(
            [
                1.0 if source_indices[route["source"]] == source_index else 0.0
                for route in routes
            ]
        )
        source_limits.append(float(source["available_m3"]))
    demand_rows = []
    demand_limits = []
    for demand_index, demand in enumerate(demands):
        demand_rows.append(
            [
                1.0 if demand_indices[route["demand"]] == demand_index else 0.0
                for route in routes
            ]
        )
        demand_limits.append(float(demand["requested_m3"]))
    route_limits = [float(route["capacity_m3"]) for route in routes]
    capacities = source_limits + demand_limits + route_limits
    inequalities = (
        source_rows
        + demand_rows
        + [
            [1.0 if row == index else 0.0 for row in range(route_count)]
            for index in range(route_count)
        ]
    )
    equality_rows: list[list[float]] = []
    equality_targets: list[float] = []
    priorities = sorted({int(demand["priority"]) for demand in demands})
    tier_optima: dict[str, float] = {}
    for priority in priorities:
        objective = [
            -1.0
            if demands[demand_indices[route["demand"]]]["priority"] == priority
            else 0.0
            for route in routes
        ]
        solution = linprog(
            objective,
            A_ub=inequalities,
            b_ub=capacities,
            A_eq=equality_rows or None,
            b_eq=equality_targets or None,
            bounds=(0.0, None),
            method="highs",
        )
        if not solution.success:
            raise ValueError(
                f"allocation optimization failed at priority {priority}: {solution.message}"
            )
        served = -float(solution.fun)
        row = [
            1.0
            if demands[demand_indices[route["demand"]]]["priority"] == priority
            else 0.0
            for route in routes
        ]
        equality_rows.append(row)
        equality_targets.append(served)
        tier_optima[str(priority)] = served

    unit_costs = [
        float(sources[source_indices[route["source"]]]["unit_cost"])
        + float(route["unit_cost"])
        for route in routes
    ]
    final = linprog(
        unit_costs,
        A_ub=inequalities,
        b_ub=capacities,
        A_eq=equality_rows,
        b_eq=equality_targets,
        bounds=(0.0, None),
        method="highs",
    )
    if not final.success:
        raise ValueError(f"minimum-cost allocation failed: {final.message}")
    allocations = [
        {
            "route": route["id"],
            "source": route["source"],
            "demand": route["demand"],
            "allocated_m3": float(final.x[index]),
            "unit_cost": unit_costs[index],
        }
        for index, route in enumerate(routes)
    ]
    demand_results = []
    for demand in demands:
        amount = sum(
            row["allocated_m3"] for row in allocations if row["demand"] == demand["id"]
        )
        demand_results.append(
            {
                "id": demand["id"],
                "requested_m3": float(demand["requested_m3"]),
                "allocated_m3": amount,
                "unmet_m3": float(demand["requested_m3"]) - amount,
                "priority": demand["priority"],
            }
        )
    return {
        "result": {
            "allocations": allocations,
            "demands": demand_results,
            "priority_service_m3": tier_optima,
            "total_cost": float(final.fun),
        }
    }
