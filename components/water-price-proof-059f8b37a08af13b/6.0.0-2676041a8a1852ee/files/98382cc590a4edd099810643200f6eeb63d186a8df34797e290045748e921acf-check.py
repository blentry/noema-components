"""Independently audit the vertices by a marginal-saving argument."""

import json
from fractions import Fraction


def q(x):
    if type(x) not in (int, float):
        raise ValueError("Expected finite numeric data")
    return Fraction(str(x))


def encode(x):
    return int(x) if x.denominator == 1 else str(x)


def check(outputs, parameters):
    try:
        f, w, r = outputs["request"], outputs["schedule"], outputs["result"]
        if f.keys() != {
            "demand_m3",
            "initial_storage_m3",
            "first_unit_cost",
            "reservoir_unit_cost",
            "executed_first_day",
        } or w.keys() != {"reservoir_m3", "purchase_m3", "cost"}:
            return False
        d1, d2 = map(q, f["demand_m3"])
        s, a, c = (
            q(f[k])
            for k in ("initial_storage_m3", "first_unit_cost", "reservoir_unit_cost")
        )
        if min(a, c) < 0 or not 0 < s <= min(d1, d2):
            return False
        x, y = map(q, w["reservoir_m3"])
        u, v = map(q, w["purchase_m3"])
        q(w["cost"])
        action = f["executed_first_day"]
        matches = True
        if action is not None:
            if (
                action.keys() != {"reservoir_m3", "purchase_m3", "receipt"}
                or not isinstance(action["receipt"], str)
                or not action["receipt"].strip()
            ):
                return False
            h = q(action["reservoir_m3"])
            if not 0 <= h <= s or d1 - h != q(action["purchase_m3"]):
                return False
            matches = x == h and u == d1 - h
            corners = [(h, 0)] if h == s else [(h, 0), (h, s - h)]
        else:
            corners = [(0, 0), (s, 0), (0, s)]
        left = s - x - y
        supplied = (d1 - u, d2 - v) == (x, y)
        ok = supplied and matches and min(left, x, y, u, v) >= 0
        # Each used option must achieve maximal savings among 0, p-c and
        # (only before execution) a-c. Remaining unused water earns zero.
        lower, upper = 0, None
        possible = ok
        if left > 0:
            upper = c
            if not action and a > c:
                possible = False
        if not action and x > 0:
            possible &= a >= c
            upper = a if upper is None else min(upper, a)
        if y > 0:
            lower = c if action else max(a, c)
        prices = (
            None
            if not possible or (upper is not None and upper < lower)
            else {
                "lower": encode(lower),
                "upper": None if upper is None else encode(upper),
            }
        )
        expected = {
            "facts": f,
            "schedule": w,
            "supply": {
                "verdict": "pass" if supplied else "fail",
                "delivered_m3": [encode(u + x), encode(v + y)],
            },
            "feasible": {
                "verdict": "pass" if ok else "fail",
                "storage_m3": [encode(s), encode(s - x), encode(left)],
                "matches_receipt": matches,
            },
            "cost_form": {
                "intercept": encode(a * u + c * x + c * y),
                "slope": encode(v),
            },
            "corners": [
                {
                    "reservoir_m3": [encode(i), encode(j)],
                    "intercept": encode(d1 * a - (a - c) * i + c * j),
                    "slope": encode(d2 - j),
                }
                for i, j in corners
            ],
            "optimal_prices": prices,
        }
        return json.dumps(expected, sort_keys=True) == json.dumps(r, sort_keys=True)
    except (AttributeError, ArithmeticError, TypeError, KeyError, ValueError):
        return False
