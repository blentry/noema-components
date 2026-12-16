"""Reconcile the two bills by separating imported and exported energy."""

import math


def _finite(x):
    return type(x) in (float, int) and math.isfinite(x)


def _close(x, expected):
    return _finite(x) and math.isclose(x, expected, rel_tol=1e-11, abs_tol=1e-10)


def check(outputs, parameters):
    try:
        result, rates = outputs["result"], outputs["request"]
        active, base = outputs["active"], outputs["baseline"]
        clock = rates["clock_s"]
        n = len(clock) - 1
        if (
            active["mode"] != "controlled"
            or base["mode"] != "disabled"
            or result["operating_status"] != active["status"]
            or active["status"] not in ("pass", "rejected")
            or not isinstance(active["network"], dict)
            or not active["network"]
            or not active["storage_bus"]
            or any(active[k] != base[k] for k in ("network", "storage_bus", "clock_s"))
            or active["clock_s"] != clock
            or n < 1
        ):
            return False
        buy, sell = rates["buy_price_per_kwh"], rates["sell_price_per_kwh"]
        for seq in (clock, active["clock_s"], base["clock_s"], buy, sell):
            if not isinstance(seq, list) or not all(map(_finite, seq)):
                return False
        if len(buy) != n or len(sell) != n:
            return False
        for name, meter in (("active", active), ("baseline", base)):
            powers, charges = meter["grid_p_mw"], result[name + "_interval_cost"]
            if any(not isinstance(seq, list) or len(seq) != n for seq in (powers, charges)):
                return False
            for i, p in enumerate(powers):
                hours = (clock[i + 1] - clock[i]) / 3600
                if not _finite(p) or hours <= 0 or buy[i] < sell[i]:
                    return False
                imported = max(p, 0) * hours * 1000
                exported = max(-p, 0) * hours * 1000
                if not _close(charges[i], imported * buy[i] - exported * sell[i]):
                    return False
            if not _close(result[name + "_cost"], math.fsum(charges)):
                return False
        return _close(result["savings"], result["baseline_cost"] - result["active_cost"])
    except (ArithmeticError, KeyError, IndexError, TypeError, ValueError):
        return False
