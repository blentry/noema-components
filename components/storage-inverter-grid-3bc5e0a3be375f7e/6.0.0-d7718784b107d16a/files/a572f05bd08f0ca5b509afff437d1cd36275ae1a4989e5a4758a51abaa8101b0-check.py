"""Independent constraint, feeder and sampled-state checks for an integrated trace."""

import math


def _require(condition):
    if not condition:
        raise ValueError("inconsistent storage evidence")


def _number(value):
    _require(type(value) in (int, float) and math.isfinite(value))
    return value


def _close(value, expected, atol=1e-8):
    _require(math.isclose(_number(value), expected, abs_tol=atol, rel_tol=1e-9))


def _series(values, count):
    _require(isinstance(values, list) and len(values) == count)
    for value in values:
        _number(value)
    return values


def _profile(value, count):
    return (
        _series(value, count) if isinstance(value, list) else [_number(value)] * count
    )


def _dispatch(cell, feeder, prices, plan, count, hours):
    profiles = [_profile(load["p_mw"], count) for load in feeder["network"].get("loads", [])]
    for field in ("buy_price_per_kwh", "sell_price_per_kwh"):
        _series(prices[field], count)
    for field in (
        "charge_kw",
        "discharge_kw",
        "battery_p_kw",
        "grid_import_kw",
        "grid_export_kw",
        "grid_p_kw",
    ):
        _series(plan[field], count)
    _require(_number(plan["interval_hours"]) == hours)
    soc = _series(plan["soc_kwh"], count + 1)
    low = _number(cell["minimum_soc_kwh"])
    high = _number(cell["maximum_soc_kwh"])
    _require(
        0 <= low <= high <= _number(cell["capacity_kwh"]) and cell["capacity_kwh"] > 0
    )
    _require(low <= _number(cell["initial_soc_kwh"]) <= high)
    _require(low <= _number(cell["terminal_soc_kwh"]) <= high)
    _require(all(low - 1e-8 <= value <= high + 1e-8 for value in soc))
    _close(soc[0], cell["initial_soc_kwh"])
    _close(soc[-1], cell["terminal_soc_kwh"])
    eta_c = _number(cell["charge_efficiency"])
    eta_d = _number(cell["discharge_efficiency"])
    _require(0 < eta_c <= 1 and 0 < eta_d <= 1)
    _require(
        min(_number(cell["charge_limit_kw"]), _number(cell["discharge_limit_kw"])) > 0
    )
    cost = 0
    for i in range(count):
        charge, discharge = plan["charge_kw"][i], plan["discharge_kw"][i]
        buy, sell = plan["grid_import_kw"][i], plan["grid_export_kw"][i]
        demand_kw = math.fsum(row[i] * 1000 for row in profiles)
        bid, offer = prices["buy_price_per_kwh"][i], prices["sell_price_per_kwh"][i]
        _require(bid >= offer)
        _require(
            min(charge, discharge, buy, sell) >= -1e-8
            and min(charge, discharge) <= 1e-8
        )
        _require(charge <= cell["charge_limit_kw"] + 1e-8)
        _require(discharge <= cell["discharge_limit_kw"] + 1e-8)
        _close(plan["battery_p_kw"][i], discharge - charge)
        _close(plan["grid_p_kw"][i], buy - sell)
        _close(buy - sell + discharge - charge, demand_kw)
        _close(soc[i + 1] - soc[i], hours * (charge * eta_c - discharge / eta_d))
        cost += hours * (buy * bid - sell * offer)
    _close(plan["net_cost"], cost)


def _inverter(request, result, count, priority):
    limit = request["inverter"]
    rated = _number(limit["s_rated_kva"])
    charge = _number(limit["charge_limit_kw"])
    discharge = _number(limit["discharge_limit_kw"])
    absorb = _number(limit.get("q_absorb_limit_kvar", rated))
    inject = _number(limit.get("q_inject_limit_kvar", rated))
    _require(rated > 0 and min(charge, discharge, absorb, inject) >= 0)
    _require(priority in ("active", "reactive"))
    command = _profile(request["q_command_kvar"], count)
    actual = result["inverter"]
    for field in (
        "battery_p_kw",
        "battery_q_kvar",
        "apparent_power_kva",
        "active_power_curtailed_kw",
        "reactive_power_limited_kvar",
    ):
        _series(actual[field], count)
    for i, requested in enumerate(result["dispatch"]["battery_p_kw"]):
        p, q = actual["battery_p_kw"][i], actual["battery_q_kvar"][i]
        p_limit = charge if requested < 0 else discharge
        q_limit = absorb if command[i] < 0 else inject
        _require(math.hypot(p, q) <= rated + 1e-8)
        p_cap = rated if priority == "active" else math.sqrt(max(0, rated**2 - q**2))
        q_cap = rated if priority == "reactive" else math.sqrt(max(0, rated**2 - p**2))
        _close(p, math.copysign(min(abs(requested), p_limit, p_cap), requested))
        _close(q, math.copysign(min(abs(command[i]), q_limit, q_cap), command[i]))
        _close(actual["apparent_power_kva"][i], math.hypot(p, q))
        _close(actual["active_power_curtailed_kw"][i], abs(requested - p))
        _close(actual["reactive_power_limited_kvar"][i], abs(command[i] - q))


def _feeder(request, snapshots, count):
    """Check sending-end current, series losses, voltage drop and both PQ balances."""
    net = request["network"]
    (slack,) = (b for b in net["buses"] if b.get("slack") is True)
    (site,) = (b for b in net["buses"] if b.get("slack") is not True)
    (line,) = net["lines"]
    ids = {slack["id"], site["id"]}
    _require(len(ids) == 2 and ids == {line["from_bus"], line["to_bus"]})
    _require(request["storage_bus"] == site["id"] and _number(net.get("sn_mva", 1)) > 0)
    _require(
        _number(line.get("c_nf_per_km", 0)) == _number(line.get("g_us_per_km", 0)) == 0
    )
    kv = _number(site["vn_kv"])
    vm = _number(slack.get("vm_pu", 1))
    length = _number(line["length_km"])
    amps = _number(line.get("max_i_ka", 1))
    _require(kv == _number(slack["vn_kv"]) and min(kv, vm, length, amps) > 0)
    r = length * _number(line["r_ohm_per_km"])
    x = length * _number(line["x_ohm_per_km"])
    _require(r >= 0 and math.hypot(r, x) > 0)
    loads = []
    for load in net.get("loads", []):
        _require(load["bus"] == site["id"])
        loads.append(
            (_profile(load["p_mw"], count), _profile(load.get("q_mvar", 0), count))
        )

    voltage_ok = []
    loading_ok = []
    for i, row in enumerate(snapshots):
        _require(type(row["snapshot"]) is int and row["snapshot"] == i)
        voltage = row["bus_vm_pu"]
        loading = row["line_loading_percent"]
        _require(set(voltage) == ids and set(loading) == {line["id"]})
        _close(voltage[slack["id"]], vm)
        p, q = _number(row["grid_p_mw"]), _number(row["grid_q_mvar"])
        # Sending voltage is line-to-line in kV. scaled_i2 = 3 * I_kA**2.
        scaled_i2 = (p * p + q * q) / (vm * kv) ** 2
        _close(row["line_losses_mw"], scaled_i2 * r, 1e-10)
        _close(row["line_reactive_losses_mvar"], scaled_i2 * x, 1e-10)
        _close(loading[line["id"]], 100 * math.sqrt(scaled_i2 / 3) / amps)
        receiving_v2 = (
            (vm * kv) ** 2 - 2 * (p * r + q * x) + scaled_i2 * (r * r + x * x)
        )
        _close(voltage[site["id"]], math.sqrt(receiving_v2) / kv)
        _close(
            p + _number(row["storage_p_mw"]),
            sum(a[i] for a, _ in loads) + scaled_i2 * r,
        )
        _close(
            q + _number(row["storage_q_mvar"]),
            sum(b[i] for _, b in loads) + scaled_i2 * x,
        )
        voltage_ok.append(
            all(
                _number(bus.get("min_vm_pu", 0))
                <= voltage[bus["id"]]
                <= _number(bus.get("max_vm_pu", 2))
                for bus in net["buses"]
            )
        )
        loading_ok.append(loading[line["id"]] <= 100)
    return voltage_ok, loading_ok


def _trace(request, feeder, result, count, hours):
    controller = request["controller"]
    delay = controller["delay_steps"]
    _require(type(delay) is int and delay >= 0)
    period = _number(controller["sample_period_s"])
    _require(math.isclose(period, 3600 * hours, rel_tol=0, abs_tol=1e-9))
    clock = _series(result["clock_s"], count + 1)
    for i, timestamp in enumerate(clock):
        _close(timestamp, i * hours * 3600)
    faults = request["faults"]
    rows = result["network"]["snapshots"]
    for series in (faults, rows, result["controller"], result["operating_window"]):
        _require(isinstance(series, list) and len(series) == count)
    voltages, loadings = _feeder(feeder, rows, count)

    cell = request["battery"]
    low, high = cell["minimum_soc_kwh"], cell["maximum_soc_kwh"]
    eta_c, eta_d = cell["charge_efficiency"], cell["discharge_efficiency"]
    thermal = request["thermal"]
    ambient = _profile(thermal["ambient_c"], count)
    resistance = _number(thermal["resistance_k_per_kw"])
    capacity = _number(thermal["capacity_kwh_per_k"])
    threshold = _number(thermal["max_c"])
    _require(min(capacity, resistance) > 0)
    _require(min(threshold, _number(thermal["initial_c"]), *ambient) >= -273.15)
    decay = math.exp(-hours / (capacity * resistance))
    soc = _series(result["soc_kwh"], count + 1)
    temp = _series(result["temperature_c"], count + 1)
    loss = _series(result["loss_kw"], count)
    _close(soc[0], cell["initial_soc_kwh"])
    _close(temp[0], thermal["initial_c"])
    inverter = result["inverter"]
    trip = "none"
    for i, row in enumerate(rows):
        fault = faults[i]
        _require(fault in ("none", "sensor_loss", "inverter_trip"))
        if trip == "none":
            trip = "overtemperature" if temp[i] >= threshold else fault
        source = i - delay if i >= delay and trip == "none" else None
        state = result["controller"][i]
        _require(state["fault"] == fault and state["trip"] == trip)
        _require(
            type(state["source_step"]) is type(source)
            and state["source_step"] == source
        )

        # Independently saturate the requested energy, then invert the cell balance.
        cmd = 0 if source is None else inverter["battery_p_kw"][source]
        requested_kwh = hours * (max(-cmd, 0) * eta_c - max(cmd, 0) / eta_d)
        _close(soc[i + 1], max(low, min(high, soc[i] + requested_kwh)))
        change = (soc[i + 1] - soc[i]) / hours
        power = row["storage_p_mw"] * 1000
        _close(power, -change / eta_c if change >= 0 else -change * eta_d)
        _close(
            row["storage_q_mvar"] * 1000,
            0 if source is None else inverter["battery_q_kvar"][source],
        )
        heat = max(-power, 0) * (1 - eta_c) + max(power, 0) * (1 / eta_d - 1)
        _close(loss[i], heat)
        _close(
            temp[i + 1],
            temp[i] * decay + (1 - decay) * (ambient[i] + resistance * heat),
        )
        healthy = max(temp[i], temp[i + 1]) < threshold and trip == "none"
        _require(
            result["operating_window"][i] is (healthy and voltages[i] and loadings[i])
        )

    limits = {
        "soc": all(low - 1e-8 <= v <= high + 1e-8 for v in soc),
        "terminal_soc": abs(soc[-1] - cell["terminal_soc_kwh"]) <= 1e-8,
        "temperature": max(temp) < threshold,
        "voltage": all(voltages),
        "line_loading": all(loadings),
        "controller": trip == "none",
    }
    _require(set(result["limits"]) == set(limits))
    _require(all(result["limits"][key] is ok for key, ok in limits.items()))
    _require(result["status"] == ("pass" if all(limits.values()) else "rejected"))


def check(outputs, parameters):
    try:
        request, result = outputs["request"], outputs["result"]
        feeder, prices = outputs["feeder"], outputs["dispatch_prices"]
        count = len(feeder["clock_s"]) - 1
        hours = _number(request["controller"]["sample_period_s"]) / 3600
        _require(count > 0 and hours > 0)
        _require(set(feeder) == {"network", "storage_bus", "clock_s"})
        _require(set(prices) == {"clock_s", "buy_price_per_kwh", "sell_price_per_kwh"})
        for source in (feeder, prices):
            _require(_series(source["clock_s"], count + 1) == result["clock_s"])
        _dispatch(request["battery"], feeder, prices, result["dispatch"], count, hours)
        _inverter(request, result, count, parameters.get("priority", "active"))
        _trace(request, feeder, result, count, hours)
        _require(
            result["exchange"]
            == {
                "mode": "controlled",
                "status": result["status"],
                "network": feeder["network"],
                "storage_bus": feeder["storage_bus"],
                "clock_s": result["clock_s"],
                "grid_p_mw": [
                    row["grid_p_mw"] for row in result["network"]["snapshots"]
                ],
            }
        )
        _require(result["tariff"] == prices)
        return True
    except (
        ArithmeticError,
        AttributeError,
        IndexError,
        KeyError,
        TypeError,
        ValueError,
    ):
        return False
