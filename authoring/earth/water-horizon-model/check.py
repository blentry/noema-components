"""Reconcile each period, model coefficients, historical bounds and the bill."""

import math


def check(outputs, parameters):
    try:
        f, p, result = (
            outputs["request"],
            outputs["price"]["unit_cost"],
            outputs["result"],
        )
        plan, model = result["schedule"], result["model"]
        past, stock, a, c = (
            f[k]
            for k in (
                "executed_first_day",
                "initial_storage_m3",
                "first_unit_cost",
                "reservoir_unit_cost",
            )
        )
        reservoir, purchases = plan["reservoir_m3"], plan["purchase_m3"]
        volume = result["storage_m3"]
        if (
            len(volume) != 3
            or len(reservoir) != 2
            or len(purchases) != 2
            or volume[0] != stock
        ):
            return False
        if result["price_range"] != {"lower": p, "upper": p} or model[
            "variables"
        ].keys() != {"r1", "r2", "b1", "b2"}:
            return False
        if model["objective"] != {
            "terms": {"r1": c, "r2": c, "b1": a, "b2": p},
            "offset": 0,
            "unit": "currency",
        }:
            return False
        rows = model["constraints"]
        if rows.keys() != {"day1", "day2", "inventory"} or rows["inventory"] != {
            "terms": {"r1": 1, "r2": 1},
            "sense": "<=",
            "unit": "m3",
            "rhs": stock,
        }:
            return False
        for i, d in enumerate(f["demand_m3"]):
            r, b = reservoir[i], purchases[i]
            if (
                min(r, b, volume[i + 1]) < -1e-8
                or not math.isclose(r + b, d, abs_tol=1e-8)
                or not math.isclose(volume[i + 1] + r, volume[i], abs_tol=1e-8)
            ):
                return False
            if rows[f"day{i + 1}"] != {
                "terms": {f"r{i + 1}": 1, f"b{i + 1}": 1},
                "sense": "=",
                "rhs": d,
                "unit": "m3",
            }:
                return False
            for prefix, key, val, limit in (
                ("r", "reservoir_m3", r, stock),
                ("b", "purchase_m3", b, d),
            ):
                lo, hi = 0, limit
                if i == 0 and past is not None:
                    lo = hi = past[key]
                    if not math.isclose(val, lo, abs_tol=1e-8):
                        return False
                if model["variables"][prefix + str(i + 1)] != {
                    "lower": lo,
                    "upper": hi,
                    "unit": "m3",
                    "domain": "continuous",
                }:
                    return False
        return math.isclose(
            plan["cost"],
            c * sum(reservoir) + a * purchases[0] + p * purchases[1],
            abs_tol=1e-8,
        )
    except (
        ArithmeticError,
        AttributeError,
        KeyError,
        IndexError,
        TypeError,
        ValueError,
    ):
        return False
