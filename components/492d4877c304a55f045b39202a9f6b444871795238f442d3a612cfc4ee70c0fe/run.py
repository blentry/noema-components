"""Intersect the affine comparisons against the vertices of the water simplex."""

from fractions import Fraction


def _q(v):
    if type(v) not in (int, float):
        raise ValueError("Expected a finite numeric quantity")
    return Fraction(str(v))


def _json(v):
    return int(v) if v.denominator == 1 else str(v)


def run(inputs, parameters):
    facts, schedule = inputs["request"], inputs["schedule"]
    if facts.keys() != {
        "demand_m3",
        "initial_storage_m3",
        "first_unit_cost",
        "reservoir_unit_cost",
        "executed_first_day",
    } or schedule.keys() != {"reservoir_m3", "purchase_m3", "cost"}:
        raise ValueError("Expected two-day water facts and metered plan")
    d1, d2 = map(_q, facts["demand_m3"])
    s, a, c = (
        _q(facts[k])
        for k in ("initial_storage_m3", "first_unit_cost", "reservoir_unit_cost")
    )
    if not 0 < s <= min(d1, d2) or min(a, c) < 0:
        raise ValueError("Require stock <= each demand and nonnegative prices")
    x, y = map(_q, schedule["reservoir_m3"])
    u, v = map(_q, schedule["purchase_m3"])
    _q(schedule["cost"])
    past = facts["executed_first_day"]
    vertices = [(0, 0), (s, 0), (0, s)]
    matches = True
    if past is not None:
        if (
            past.keys() != {"receipt", "reservoir_m3", "purchase_m3"}
            or not isinstance(past["receipt"], str)
            or not past["receipt"].strip()
        ):
            raise ValueError("Missing receipt for the past action")
        h, b = _q(past["reservoir_m3"]), _q(past["purchase_m3"])
        if not 0 <= h <= s or h + b != d1:
            raise ValueError("Inconsistent past action")
        matches = (x, u) == (h, b)
        vertices = [(h, 0), (h, s - h)] if s > h else [(h, 0)]
    supplied = x + u == d1 and y + v == d2
    feasible = supplied and matches and min(x, y, u, v) >= 0 and x + y <= s
    fixed = c * (x + y) + a * u
    lo, hi, impossible = Fraction(0), None, not feasible
    corners = []
    for r1, r2 in vertices:
        other = c * (r1 + r2) + a * (d1 - r1)
        factor = d2 - r2
        corners.append(
            {
                "reservoir_m3": [_json(r1), _json(r2)],
                "intercept": _json(other),
                "slope": _json(factor),
            }
        )
        # fixed + v*p <= other + factor*p
        if factor > v:
            lo = max(lo, (fixed - other) / (factor - v))
        elif factor < v:
            limit = (other - fixed) / (v - factor)
            hi = limit if hi is None else min(hi, limit)
        elif fixed > other:
            impossible = True
    condition = (
        None
        if impossible or (hi is not None and hi < lo)
        else {
            "lower": _json(lo),
            "upper": _json(hi) if hi is not None else None,
        }
    )
    return {
        "result": {
            "facts": facts,
            "schedule": schedule,
            "supply": {
                "verdict": "pass" if supplied else "fail",
                "delivered_m3": [_json(x + u), _json(y + v)],
            },
            "feasible": {
                "verdict": "pass" if feasible else "fail",
                "storage_m3": [_json(s), _json(s - x), _json(s - x - y)],
                "matches_receipt": matches,
            },
            "cost_form": {"intercept": _json(fixed), "slope": _json(v)},
            "corners": corners,
            "optimal_prices": condition,
        }
    }
