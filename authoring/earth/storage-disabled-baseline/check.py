"""Independent high-voltage root for a balanced two-bus series line, storage off."""

import math


def _number(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("Expected a finite number")
    return value


def _load(profile, count, tick):
    if isinstance(profile, list):
        if len(profile) != count:
            raise ValueError("Wrong load horizon")
        profile = profile[tick]
    return _number(profile)


def check(outputs, parameters):
    try:
        request = outputs["request"]
        net = request["network"]
        clock = request["clock_s"]
        n = len(clock) - 1
        seconds = _number(clock[-1]) / n
        exchange = outputs["result"]["exchange"]
        (source,) = (b for b in net["buses"] if b.get("slack") is True)
        (site,) = (b for b in net["buses"] if b.get("slack") is not True)
        (line,) = net["lines"]
        loads = net.get("loads", [])
        length = _number(line["length_km"])
        r = length * _number(line["r_ohm_per_km"])
        x = length * _number(line["x_ohm_per_km"])
        kv = _number(source["vn_kv"])
        voltage = kv * _number(source.get("vm_pu", 1))
        if (
            min(n, seconds, length, kv, voltage) <= 0
            or set(request) != {"network", "storage_bus", "clock_s"}
            or not isinstance(clock, list)
            or any(not math.isclose(_number(v), i * seconds, abs_tol=1e-9, rel_tol=0)
                   for i, v in enumerate(clock))
            or site["id"] != request["storage_bus"]
            or source["id"] == site["id"]
            or _number(site["vn_kv"]) != kv
            or {line["from_bus"], line["to_bus"]} != {source["id"], site["id"]}
            or r < 0
            or not math.hypot(r, x)
            or line.get("c_nf_per_km", 0) != 0
            or line.get("g_us_per_km", 0) != 0
            or any(load["bus"] != site["id"] for load in loads)
            or exchange["network"] != net
            or exchange["storage_bus"] != site["id"]
            or exchange["mode"] != "disabled"
            or exchange["clock_s"] != clock
            or len(exchange["grid_p_mw"]) != n
        ):
            return False
        for i, measured in enumerate(exchange["grid_p_mw"]):
            p = math.fsum(_load(load["p_mw"], n, i) for load in loads)
            q = math.fsum(_load(load.get("q_mvar", 0), n, i) for load in loads)
            s2 = p * p + q * q
            b = voltage**2 - 2 * (r * p + x * q)
            u = (b + math.sqrt(b * b - 4 * (r * r + x * x) * s2)) / 2
            if u <= 0 or not math.isclose(
                _number(measured), p + r * s2 / u, abs_tol=2e-10, rel_tol=1e-10
            ):
                return False
        return True
    except (ArithmeticError, AttributeError, IndexError, KeyError, TypeError, ValueError):
        return False
