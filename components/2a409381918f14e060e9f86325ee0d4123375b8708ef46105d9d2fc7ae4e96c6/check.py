"""Reconstruct both invoices from interval meters before accepting a budget verdict."""

import math
from itertools import pairwise


def _number(x):
    if type(x) not in (int, float) or not math.isfinite(x):
        raise ValueError("Expected a finite amount")
    return x


def _reconcile(actual, expected):
    if not math.isclose(_number(actual), expected, abs_tol=1e-10, rel_tol=1e-12):
        raise ValueError("Unreconciled interval bill")


def _invoice(meter, rates, amounts):
    clock = rates["clock_s"]
    if len(clock) < 2 or meter["clock_s"] != clock:
        raise ValueError("Mismatched billing window")
    charges = []
    for (begin, end), p, buy, sell, amount in zip(
        pairwise(clock), meter["grid_p_mw"], rates["buy_price_per_kwh"],
        rates["sell_price_per_kwh"], amounts, strict=True,
    ):
        if _number(end) <= _number(begin) or _number(buy) < _number(sell):
            raise ValueError("Invalid time interval or tariff")
        energy = _number(p) * (end - begin) / 3.6
        charge = max(energy, 0) * buy - max(-energy, 0) * sell
        _reconcile(amount, charge)
        charges.append(charge)
    return math.fsum(charges)


def check(outputs, parameters):
    try:
        bill, verdict = outputs["bill"], outputs["result"]
        value, rates = bill["value"], bill["request"]
        active, baseline = bill["inputs"]["active"], bill["inputs"]["baseline"]
        if (
            active["mode"] != "controlled" or baseline["mode"] != "disabled"
            or active["status"] not in ("pass", "rejected")
            or value["operating_status"] != active["status"]
            or not isinstance(active["network"], dict) or not active["network"]
            or not active["storage_bus"]
            or any(active[k] != baseline[k] for k in ("storage_bus", "network"))
        ):
            return False
        actual = _invoice(active, rates, value["active_interval_cost"])
        other = _invoice(baseline, rates, value["baseline_interval_cost"])
        _reconcile(value["active_cost"], actual)
        _reconcile(value["baseline_cost"], other)
        _reconcile(value["savings"], other - actual)
        # The tolerance is for reconstructing interval arithmetic, never the budget test.
        limit = _number(outputs["request"]["max_active_cost"])
        cost = value["active_cost"]
        remaining = limit - cost
        return (
            _number(verdict["active_cost"]) == cost
            and _number(verdict["max_active_cost"]) == limit
            and _number(verdict["headroom"]) == remaining
            and verdict["decision"]["verdict"] == ("fail" if remaining < 0 else "pass")
            and bool(verdict["decision"]["basis"].strip())
        )
    except (ArithmeticError, AttributeError, KeyError, TypeError, ValueError):
        return False
