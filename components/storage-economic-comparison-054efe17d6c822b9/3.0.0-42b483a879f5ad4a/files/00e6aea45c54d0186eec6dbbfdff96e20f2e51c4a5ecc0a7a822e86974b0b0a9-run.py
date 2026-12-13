"""Settle two physical grid meters at one tariff, without rescheduling."""

import math
from itertools import pairwise


def _series(values, count):
    if (
        not isinstance(values, list)
        or len(values) != count
        or not all(type(x) in (int, float) and math.isfinite(x) for x in values)
    ):
        raise ValueError("Expected a finite series on the metering horizon")
    return values


def run(inputs, parameters):
    active, base, tariff = inputs["active"], inputs["baseline"], inputs["request"]
    if (
        active["mode"] != "controlled"
        or active["status"] not in ("pass", "rejected")
        or base["mode"] != "disabled"
        or not isinstance(base["network"], dict)
        or not base["network"]
        or not base["storage_bus"]
        or active["storage_bus"] != base["storage_bus"]
        or active["network"] != base["network"]
    ):
        raise ValueError("Require controlled and disabled meters on the same feeder and loads")
    count = len(tariff["clock_s"]) - 1
    clock = _series(tariff["clock_s"], count + 1)
    if count < 1 or any(b <= a for a, b in pairwise(clock)):
        raise ValueError("Expected strictly increasing interval boundaries in seconds")
    buy = _series(tariff["buy_price_per_kwh"], count)
    sell = _series(tariff["sell_price_per_kwh"], count)
    if any(b < s for b, s in zip(buy, sell)):
        raise ValueError("Each buy price must be at least the export price")

    def bill(meter):
        if _series(meter["clock_s"], count + 1) != clock:
            raise ValueError("Tariff and both meters must refer to the same time intervals")
        power = _series(meter["grid_p_mw"], count)
        return [
            p * 1000 * (end - start) / 3600 * (b if p >= 0 else s)
            for p, (start, end), b, s in zip(power, pairwise(clock), buy, sell, strict=True)
        ]

    actual, baseline = bill(active), bill(base)
    cost, reference = math.fsum(actual), math.fsum(baseline)
    if not all(math.isfinite(v) for v in (cost, reference, reference - cost)):
        raise ValueError("Non-finite cost")
    return {
        "result": {
            "operating_status": active["status"],
            "active_interval_cost": actual,
            "baseline_interval_cost": baseline,
            "active_cost": cost,
            "baseline_cost": reference,
            "savings": reference - cost,
        }
    }
