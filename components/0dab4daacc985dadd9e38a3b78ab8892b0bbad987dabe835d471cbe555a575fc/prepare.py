"""Turn daily positions into a single priority network, then replay its withdrawals."""

import math
from fractions import Fraction


def _nonnegative(*values):
    return all(type(v) in (int, float) and math.isfinite(v) and v >= 0 for v in values)


def allocation(inputs, parameters):
    f, price = inputs["request"], inputs["price"]
    if f.keys() != {
        "demand_m3",
        "initial_storage_m3",
        "reservoir_unit_cost",
        "first_unit_cost",
        "executed_first_day",
    } or price.keys() != {"unit_cost"}:
        raise ValueError("Expected two-day lossless facts and one second-day tariff")
    demand, stock = f["demand_m3"], f["initial_storage_m3"]
    rates = [f["first_unit_cost"], price["unit_cost"]]
    if (
        not isinstance(demand, list)
        or len(demand) != 2
        or not _nonnegative(*demand, stock, *rates, f["reservoir_unit_cost"])
        or not 0 < stock <= min(demand)
    ):
        raise ValueError(
            "Expected nonnegative finite prices and positive stock no larger than either demand"
        )
    past = f["executed_first_day"]
    if past is not None:
        if (
            not isinstance(past, dict)
            or past.keys() != {"receipt", "reservoir_m3", "purchase_m3"}
            or not isinstance(past["receipt"], str)
            or not past["receipt"].strip()
        ):
            raise ValueError(
                "A past action requires its receipt and both metered volumes"
            )
        x, b = past["reservoir_m3"], past["purchase_m3"]
        if (
            not _nonnegative(x, b)
            or x > stock
            or Fraction(str(x)) + Fraction(str(b)) != Fraction(str(demand[0]))
        ):
            raise ValueError("Past action does not reconcile with the first day")
    network = {
        "sources": [
            {"id": "r", "available_m3": stock, "unit_cost": f["reservoir_unit_cost"]}
        ],
        "demands": [],
        "routes": [],
    }
    for i, (d, rate) in enumerate(zip(demand, rates, strict=True), 1):
        day, buy = f"day{i}", f"b{i}"
        network["sources"].append({"id": buy, "available_m3": d, "unit_cost": rate})
        network["demands"].append({"id": day, "requested_m3": d, "priority": 0})
        for source, route, field, cap in (
            ("r", f"r{i}", "reservoir_m3", stock),
            (buy, buy, "purchase_m3", d),
        ):
            network["routes"].append(
                {
                    "id": route,
                    "source": source,
                    "demand": day,
                    "capacity_m3": past[field] if past and i == 1 else cap,
                    "unit_cost": 0,
                }
            )
    return {"request": network}


def balance(inputs, parameters):
    stock = inputs["request"]["initial_storage_m3"]
    flows = {r["route"]: r["allocated_m3"] for r in inputs["allocation"]["allocations"]}
    return {
        "request": {
            "interval_hours": 24,
            "inflow_m3_s": [0, 0],
            "reservoir": {
                "capacity_m3": stock,
                "initial_storage_m3": stock,
                "surface_area_m2": 0,
            },
            "withdrawal_m3_s": [flows[route] / 86400 for route in ("r1", "r2")],
        }
    }
