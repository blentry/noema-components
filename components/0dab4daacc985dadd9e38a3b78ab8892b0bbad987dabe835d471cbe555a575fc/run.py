"""Compile the joint minimum-cost problem with explicit day boundaries."""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "finite-linear-solve"))
from linear_model import program, row, variable


def run(inputs, parameters):
    facts, p = inputs["request"], inputs["price"]["unit_cost"]
    stock, past = facts["initial_storage_m3"], facts["executed_first_day"]
    served = inputs["allocation"]["priority_service_m3"]["0"]
    if not math.isclose(served, sum(facts["demand_m3"]), abs_tol=1e-8):
        raise ValueError("The service tier must be met before minimizing cost")
    variables, constraints = {}, {}
    for i, demand in enumerate(facts["demand_m3"], 1):
        for name, field, upper in (
            (f"r{i}", "reservoir_m3", stock),
            (f"b{i}", "purchase_m3", demand),
        ):
            bounds = (past[field], past[field]) if i == 1 and past else (0, upper)
            variables[name] = variable(*bounds, "m3")
        constraints[f"day{i}"] = row({f"r{i}": 1, f"b{i}": 1}, "=", demand, "m3")
    constraints["inventory"] = row({"r1": 1, "r2": 1}, "<=", stock, "m3")
    rates = {
        "r1": facts["reservoir_unit_cost"],
        "r2": facts["reservoir_unit_cost"],
        "b1": facts["first_unit_cost"],
        "b2": p,
    }
    flow = {r["route"]: r["allocated_m3"] for r in inputs["allocation"]["allocations"]}
    return {
        "result": {
            "model": program(variables, constraints, rates, unit="currency"),
            "schedule": {
                "reservoir_m3": [flow["r1"], flow["r2"]],
                "purchase_m3": [flow["b1"], flow["b2"]],
                "cost": inputs["allocation"]["total_cost"],
            },
            "storage_m3": inputs["balance"]["storage_m3"],
            "price_range": {"lower": p, "upper": p},
        }
    }
