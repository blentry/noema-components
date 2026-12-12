"""Request adapters for three separately bound Noema calls."""

import math


def _number(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("expected a finite number")
    return value


def _profile(value, steps):
    values = value if isinstance(value, list) else [value] * steps
    if len(values) != steps:
        raise ValueError("profile length differs from dispatch horizon")
    return [_number(item) for item in values]


def _validate(request):
    schedule = request["battery_request"]
    steps = len(schedule["load_kw"])
    hours = _number(schedule["interval_hours"])
    controller = request["controller"]
    period = _number(controller["sample_period_s"])
    if (
        not steps
        or hours <= 0
        or not math.isclose(period, hours * 3600, abs_tol=1e-9, rel_tol=0)
    ):
        raise ValueError("controller and dispatch must share one positive clock")
    delay = controller["delay_steps"]
    if type(delay) is not int or delay < 0:
        raise ValueError("delay_steps must be a nonnegative integer")
    faults = request["faults"]
    if (
        not isinstance(faults, list)
        or len(faults) != steps
        or any(
            fault not in ("none", "sensor_loss", "inverter_trip") for fault in faults
        )
    ):
        raise ValueError("provide one supported fault state per interval")

    thermal = request["thermal"]
    if (
        min(
            _number(thermal["resistance_k_per_kw"]),
            _number(thermal["capacity_kwh_per_k"]),
        )
        <= 0
    ):
        raise ValueError("thermal resistance and capacity must be positive")
    ambient = _profile(thermal["ambient_c"], steps)
    if (
        min(_number(thermal["initial_c"]), _number(thermal["max_c"]), *ambient)
        < -273.15
    ):
        raise ValueError("invalid absolute temperature")
    _profile(request["q_command_kvar"], steps)

    # The independent line equations cover a series feeder with one PQ bus.
    net = request["network"]
    (slack,) = (bus for bus in net["buses"] if bus.get("slack") is True)
    (site,) = (bus for bus in net["buses"] if bus.get("slack") is not True)
    (line,) = net["lines"]
    if (
        request["storage_bus"] != site["id"]
        or site["id"] == slack["id"]
        or site["vn_kv"] != slack["vn_kv"]
        or _number(site["vn_kv"]) <= 0
        or _number(slack.get("vm_pu", 1)) <= 0
        or {line["from_bus"], line["to_bus"]} != {site["id"], slack["id"]}
        or _number(line.get("c_nf_per_km", 0)) != 0
        or _number(line.get("g_us_per_km", 0)) != 0
        or _number(line["length_km"]) <= 0
        or _number(line["r_ohm_per_km"]) < 0
        or _number(line.get("max_i_ka", 1)) <= 0
        or not math.hypot(line["r_ohm_per_km"], _number(line["x_ohm_per_km"]))
    ):
        raise ValueError("expected a two-bus series feeder with storage at the PQ bus")
    for load in net.get("loads", []):
        if load["bus"] != site["id"]:
            raise ValueError("all loads must be at the storage bus")
        _profile(load["p_mw"], steps)
        _profile(load.get("q_mvar", 0), steps)


def battery(inputs, p):
    request = inputs["request"]
    _validate(request)
    return {"request": request["battery_request"]}


def inverter(inputs, p):
    request = inputs["request"]
    dispatch = inputs["dispatch"]
    schedule = request["battery_request"]
    if dispatch["interval_hours"] != schedule["interval_hours"] or len(
        dispatch["battery_p_kw"]
    ) != len(schedule["load_kw"]):
        raise ValueError("dispatch clock changed")
    return {
        "request": {
            "battery_p_kw": dispatch["battery_p_kw"],
            "q_command_kvar": request["q_command_kvar"],
            "inverter": request["inverter"],
        }
    }


def network(inputs, p):
    """Delay limited setpoints, then apply local interlocks at the current tick."""
    request = inputs["request"]
    schedule = request["battery_request"]
    cell = schedule["battery"]
    hours = schedule["interval_hours"]
    steps = len(schedule["load_kw"])
    limited = inputs["inverter"]
    if any(len(limited[name]) != steps for name in ("battery_p_kw", "battery_q_kvar")):
        raise ValueError("inverter clock changed")
    delay = request["controller"]["delay_steps"]
    thermal = request["thermal"]
    ambient = _profile(thermal["ambient_c"], steps)
    resistance = thermal["resistance_k_per_kw"]
    tau = resistance * thermal["capacity_kwh_per_k"]
    gain = -math.expm1(-hours / tau)
    temperature = thermal["initial_c"]
    energy = cell["initial_soc_kwh"]
    charging = cell["charge_efficiency"]
    discharging = cell["discharge_efficiency"]
    tripped = False
    active = []
    reactive = []

    for tick in range(steps):
        if request["faults"][tick] != "none" or temperature >= thermal["max_c"]:
            tripped = True
        source = tick - delay
        if tripped or source < 0:
            power = kvar = 0.0
        else:
            # Clipping or delaying a charge can leave less energy for discharge.
            headroom = max(0, cell["maximum_soc_kwh"] - energy)
            available = max(0, energy - cell["minimum_soc_kwh"])
            power = min(
                available * discharging / hours,
                max(-headroom / (hours * charging), limited["battery_p_kw"][source]),
            )
            kvar = limited["battery_q_kvar"][source]
        active.append(power)
        reactive.append(kvar)
        stored_kw = -power * charging if power < 0 else -power / discharging
        energy += hours * stored_kw
        heat_kw = -power - stored_kw
        temperature += gain * (ambient[tick] + resistance * heat_kw - temperature)

    return {
        "request": {
            "storage_schedule": {"battery_p_kw": active, "battery_q_kvar": reactive},
            "network": request["network"],
            "storage_bus": request["storage_bus"],
        }
    }
