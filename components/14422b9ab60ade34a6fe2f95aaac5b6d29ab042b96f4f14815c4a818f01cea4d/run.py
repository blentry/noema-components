"""Sample a two-pump tank, look up the invoked RTL response and integrate one hold."""

import base64
import hashlib
import math

MOTOR_FIELDS = {
    "supply_v", "resistance_ohm", "torque_nm_per_a", "inertia_kg_m2",
    "drag_nm_s_per_rad", "displacement_l_per_rad", "heat_capacity_j_per_k", "cooling_w_per_k",
}
SCAN_FIELDS = {
    "draw_l_s", "manual_request", "pump_fault", "permit", "sensor", "controller",
    "reset", "drop_packet",
}


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def _validate(request):
    fields = {
        "sample_ms", "telemetry_ms", "motor", "ambient_c", "trip_c",
        "initial_l", "capacity_l", "start_l", "stop_l", "scans",
    }
    if not isinstance(request, dict) or set(request) != fields:
        raise ValueError(f"Required device fields: {sorted(fields)}")
    for name in ("sample_ms", "telemetry_ms"):
        if type(request[name]) is not int or request[name] <= 0:
            raise ValueError(f"{name} must be a positive integer")
    if request["telemetry_ms"] % request["sample_ms"]:
        raise ValueError("Telemetry period must be a multiple of the scan period")
    motor = request["motor"]
    if not isinstance(motor, dict) or set(motor) != MOTOR_FIELDS:
        raise ValueError(f"Required motor fields: {sorted(MOTOR_FIELDS)}")
    if not all(_number(v) and v > 0 for v in motor.values()):
        raise ValueError("Motor parameters must be finite and positive")
    if not all(_number(request[k]) for k in fields - {"motor", "scans"}):
        raise ValueError("Device settings must be finite numbers")
    if not -273.15 < request["ambient_c"] < request["trip_c"]:
        raise ValueError("Invalid ambient or winding trip temperature")
    capacity = request["capacity_l"]
    if not 0 <= request["start_l"] < request["stop_l"] <= capacity:
        raise ValueError("Invalid tank hysteresis thresholds")
    if not 0 <= request["initial_l"] <= capacity:
        raise ValueError("Initial volume outside the tank")
    if not isinstance(request["scans"], list) or not request["scans"]:
        raise ValueError("At least one sampling interval is required")
    for index, scan in enumerate(request["scans"]):
        if not isinstance(scan, dict) or set(scan) - SCAN_FIELDS:
            raise ValueError(f"Unexpected scan fields at {index}")
        if not _number(scan.get("draw_l_s")) or scan["draw_l_s"] < 0:
            raise ValueError(f"Invalid draw at {index}")
        for name in ("pump_fault", "manual_request"):
            mask = scan.get(name, 0)
            if type(mask) is not int or mask not in range(4):
                raise ValueError(f"{name} must be a two-bit integer")
        if any(type(scan.get(k, False)) is not bool for k in ("permit", "reset", "drop_packet")):
            raise ValueError(f"Invalid discrete signal at {index}")
        if scan.get("sensor", "ok") not in ("ok", "lost", "stale"):
            raise ValueError(f"Invalid level sensor status at {index}")
        if scan.get("controller", "ok") not in ("ok", "watchdog"):
            raise ValueError(f"Invalid controller status at {index}")
        if scan.get("drop_packet") and index * request["sample_ms"] % request["telemetry_ms"]:
            raise ValueError(f"No telemetry packet scheduled at {index}")


def _table(upstream, sample_ms):
    if not isinstance(upstream, dict) or not upstream:
        raise ValueError("The interlock result is required")
    report = upstream.get("implementation")
    rows = upstream.get("observations")
    if (
        not isinstance(report, dict)
        or report.get("device") != "iCE40HX1K-TQ144"
        or report.get("physical_route_status") != "success"
        or report.get("simulator_vector_count") != 256
        or not isinstance(rows, list)
        or len(rows) != 256
    ):
        raise ValueError("Incomplete dual-pump implementation or simulation")
    delay = report.get("max_async_path_delay_ns")
    if not _number(delay) or not 0 < delay < sample_ms * 1_000_000:
        raise ValueError("Interlock path delay must fit within a sample")
    image = base64.b64decode(report.get("bitstream_base64", ""), validate=True)
    if not image or hashlib.sha256(image).hexdigest() != report.get("bitstream_sha256"):
        raise ValueError("Invalid interlock bitstream digest")
    commands = []
    for row in rows:
        value = row.get("pump_command") if isinstance(row, dict) else None
        if type(value) is not int or value not in range(4):
            raise ValueError("Invalid two-bit RTL command")
        commands.append(value)
    return bytes(commands)


def _convolution(rate, loss, dt):
    """Integral of exp(-rate*t - loss*(dt-t)), including coincident poles."""
    gap = abs(rate - loss)
    area = -math.expm1(-gap * dt) / gap if gap else dt
    return math.exp(-min(rate, loss) * dt) * area


def _pump(motor, dt, speed, rise, enabled):
    # Negligible armature inductance. Open circuit during coast, with no braking current.
    resistance = motor["resistance_ohm"]
    constant = motor["torque_nm_per_a"]
    voltage = motor["supply_v"] if enabled else 0.0
    drag = motor["drag_nm_s_per_rad"]
    if enabled:
        drag += constant**2 / resistance
    rate = drag / motor["inertia_kg_m2"]
    steady = constant * voltage / (resistance * drag)
    deviation = speed - steady
    angle = steady * dt + deviation * _convolution(rate, 0.0, dt)
    final_speed = speed * math.exp(-rate * dt) - steady * math.expm1(-rate * dt)

    # i(t) = dc + transient * exp(-rate*t). Integrate R*i^2 against thermal decay.
    dc = (voltage - constant * steady) / resistance
    transient = -constant * deviation / resistance if enabled else 0.0
    capacity = motor["heat_capacity_j_per_k"]
    cooling = motor["cooling_w_per_k"] / capacity
    heating = resistance * (
        dc**2 * _convolution(0.0, cooling, dt)
        + 2 * dc * transient * _convolution(rate, cooling, dt)
        + transient**2 * _convolution(2 * rate, cooling, dt)
    )
    final_rise = rise * math.exp(-cooling * dt) + heating / capacity
    supply_j = voltage * (voltage * dt - constant * angle) / resistance
    pumped_l = angle * motor["displacement_l_per_rad"]
    return final_speed, final_rise, pumped_l, supply_j


def run(inputs, parameters):
    request = inputs.get("request")
    _validate(request)
    sample_ms = request["sample_ms"]
    dt = sample_ms / 1000
    table = _table(inputs.get("upstream"), sample_ms)
    level = request["initial_l"]
    ambient = request["ambient_c"]
    speed = [0.0, 0.0]
    rise = [0.0, 0.0]
    last_good = None
    demand = thermal = 0
    tripped = False
    control, plant, packets, missing = [], [], [], []
    tank_status = "pass"

    for index, scan in enumerate(request["scans"]):
        now = index * sample_ms
        temperatures = [ambient + value for value in rise]
        sensor = scan.get("sensor", "ok")
        controller = scan.get("controller", "ok")
        if sensor == "ok":
            last_good = level
        reading = None if sensor == "lost" else last_good
        if sensor == "ok" and controller == "ok":
            if reading <= request["start_l"]:
                demand = 3
            elif reading >= request["stop_l"]:
                demand = 0

        alarms = []
        if not scan.get("permit", True):
            alarms.append("permit_lost")
        if sensor != "ok":
            alarms.append("sensor_" + sensor)
        if controller != "ok":
            alarms.append(controller)
        if alarms:
            tripped = True
        elif scan.get("reset"):
            tripped = False
            thermal = 0
        if tripped:
            alarms.append("trip_latched")
        for pump, temperature in enumerate(temperatures):
            if temperature >= request["trip_c"]:
                thermal |= 1 << pump
        if thermal:
            alarms.append("thermal_trip")
        if scan.get("pump_fault"):
            alarms.append("pump_fault")
        faults = thermal | scan.get("pump_fault", 0)
        auto = "manual_request" not in scan
        manual = scan.get("manual_request", 0)
        # Same mixed-radix order as prepare's (2, 4, 4, 2, 4) product.
        row = (int(auto) << 7) | (demand << 5) | (manual << 3) | (int(not tripped) << 2) | faults
        command = table[row]
        control.append({
            "at_ms": now, "sensor_l": reading, "auto_request": demand,
            "safety_ok": not tripped, "thermal_mask": thermal, "pump_fault": faults,
            "vector": row, "pump_command": command, "alarms": alarms,
        })
        if now % request["telemetry_ms"] == 0:
            seq = now // request["telemetry_ms"]
            if scan.get("drop_packet"):
                missing.append(seq)
            else:
                packets.append({
                    "seq": seq, "at_ms": now, "sensor_l": reading,
                    "winding_c": temperatures, "pump_command": command, "alarms": alarms,
                })

        delivered, energy = [], []
        for pump in range(2):
            speed[pump], rise[pump], volume, work = _pump(
                request["motor"], dt, speed[pump], rise[pump], command & (1 << pump)
            )
            delivered.append(volume)
            energy.append(work)
        balance = level + sum(delivered) - scan["draw_l_s"] * dt
        level = min(request["capacity_l"], max(0.0, balance))
        if balance != level:
            tank_status = "rejected"
        plant.append({
            "end_ms": now + sample_ms, "speed_rad_s": speed.copy(),
            "winding_c": [ambient + value for value in rise],
            "pumped_l": delivered, "supply_j": energy, "tank_l": level,
            "unserved_l": max(0.0, -balance), "spill_l": max(0.0, balance - level),
        })

    delivery = "unknown" if missing else "pass"
    return {"result": {
        "interlock": {"vectors": len(table), "commands_sha256": hashlib.sha256(table).hexdigest()},
        "control": control,
        "plant": plant,
        "telemetry": {"packets": packets, "missing": missing},
        "assessment": {
            "tank": tank_status,
            "telemetry": delivery,
            "integration": "rejected" if tank_status == "rejected" else delivery,
        },
    }}
