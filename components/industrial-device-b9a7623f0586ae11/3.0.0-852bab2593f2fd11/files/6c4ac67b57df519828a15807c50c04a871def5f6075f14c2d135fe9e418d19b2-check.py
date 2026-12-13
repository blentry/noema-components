"""Audit the digital trace and the continuous plant without using the simulator."""

import hashlib
import math
from itertools import product


def _multiply(left, right):
    columns = list(zip(*right))
    return [[math.sumprod(row, column) for column in columns] for row in left]


def _transition(motor, seconds, powered):
    # x = [1, w, w², T-Tamb, integral(w), integral(V*i)]. The quadratic lift
    # makes the Joule term linear in x. Compute exp(A*dt) by scaling and squaring.
    voltage = motor["supply_v"]
    k = motor["torque_nm_per_a"]
    inertia = motor["inertia_kg_m2"]
    conductance = 1 / motor["resistance_ohm"] if powered else 0.0
    accel = k * voltage * conductance / inertia
    braking = (motor["drag_nm_s_per_rad"] + k * k * conductance) / inertia
    capacity = motor["heat_capacity_j_per_k"]
    heating = conductance / capacity
    loss = motor["cooling_w_per_k"] / capacity
    matrix = [
        [0, 0, 0, 0, 0, 0],
        [accel, -braking, 0, 0, 0, 0],
        [0, 2 * accel, -2 * braking, 0, 0, 0],
        [voltage**2 * heating, -2 * voltage * k * heating, k**2 * heating, -loss, 0, 0],
        [0, 1, 0, 0, 0, 0],
        [voltage**2 * conductance, -voltage * k * conductance, 0, 0, 0, 0],
    ]
    halvings = max(0, math.frexp(seconds * max(2 * braking, loss))[1])
    step = math.ldexp(seconds, -halvings)
    scaled = [[v * step for v in row] for row in matrix]
    result = [[float(i == j) for j in range(6)] for i in range(6)]
    term = result
    for order in range(1, 21):
        term = [[v / order for v in row] for row in _multiply(term, scaled)]
        result = [[a + b for a, b in zip(r, t)] for r, t in zip(result, term)]
    for _ in range(halvings):
        result = _multiply(result, result)
    return result


def _truth_table():
    # Independent per-channel permissives, indexed by the actual five input values.
    rows = {}
    for auto, demand, manual, permit, faults in product(
        (False, True), range(4), range(4), (False, True), range(4)
    ):
        requested = demand if auto else manual
        command = sum(bit for bit in (1, 2) if permit and requested & bit and not faults & bit)
        rows[auto, demand, manual, permit, faults] = (len(rows), command)
    return rows


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def _match(value, expected):
    if isinstance(expected, dict):
        return isinstance(value, dict) and value.keys() == expected.keys() and all(
            _match(value[k], v) for k, v in expected.items()
        )
    if isinstance(expected, list):
        return isinstance(value, list) and len(value) == len(expected) and all(
            _match(v, e) for v, e in zip(value, expected)
        )
    if type(expected) is float:
        return _finite(value) and math.isclose(value, expected, abs_tol=1e-10, rel_tol=1e-10)
    return type(value) is type(expected) and value == expected


def _valid(request):
    settings = {"ambient_c", "trip_c", "initial_l", "capacity_l", "start_l", "stop_l"}
    intervals = {"sample_ms", "telemetry_ms"}
    if set(request) != settings | intervals | {"motor", "scans"}:
        return False
    if any(type(request[k]) is not int or request[k] <= 0 for k in intervals):
        return False
    if request["telemetry_ms"] % request["sample_ms"] or not all(_finite(request[k]) for k in settings):
        return False
    motor = request["motor"]
    if len(motor) != 8 or not all(_finite(v) and v > 0 for v in motor.values()):
        return False
    if not 0 <= request["start_l"] < request["stop_l"] <= request["capacity_l"]:
        return False
    if not 0 <= request["initial_l"] <= request["capacity_l"]:
        return False
    if not -273.15 < request["ambient_c"] < request["trip_c"]:
        return False
    if not isinstance(request["scans"], list) or not request["scans"]:
        return False
    for i, scan in enumerate(request["scans"]):
        if set(scan) - {"draw_l_s", "manual_request", "pump_fault", "permit", "reset",
                         "drop_packet", "controller", "sensor"}:
            return False
        if not _finite(scan["draw_l_s"]) or scan["draw_l_s"] < 0:
            return False
        for k in ("manual_request", "pump_fault"):
            if k in scan and (type(scan[k]) is not int or not 0 <= scan[k] <= 3):
                return False
        if any(type(scan[k]) is not bool for k in ("reset", "permit", "drop_packet") if k in scan):
            return False
        if scan.get("sensor", "ok") not in ("ok", "lost", "stale"):
            return False
        if scan.get("controller", "ok") not in ("ok", "watchdog"):
            return False
        if scan.get("drop_packet") and i * request["sample_ms"] % request["telemetry_ms"]:
            return False
    return True


def _audit(request, result):
    if not _valid(request) or set(result) != {"interlock", "control", "plant", "telemetry", "assessment"}:
        return False
    scans = request["scans"]
    if any(not isinstance(result[k], list) or len(result[k]) != len(scans) for k in ("control", "plant")):
        return False
    table = _truth_table()
    digest = hashlib.sha256(bytes(cmd for _, cmd in table.values())).hexdigest()
    if not _match(result["interlock"], {"commands_sha256": digest, "vectors": len(table)}):
        return False

    dt = request["sample_ms"] / 1000
    motor = request["motor"]
    transition = [_transition(motor, dt, enabled) for enabled in (False, True)]
    ambient = request["ambient_c"]
    level = request["initial_l"]
    angular_speed = [0.0, 0.0]
    winding = [float(ambient), float(ambient)]
    fresh = None
    demand = 0
    enabled = True
    blocked = set()
    packets, missing = [], []
    within_capacity = True
    for i, scan in enumerate(scans):
        now = i * request["sample_ms"]
        sensor = scan.get("sensor", "ok")
        watchdog = scan.get("controller") == "watchdog"
        if sensor == "ok":
            fresh = level
            if not watchdog and (level <= request["start_l"] or level >= request["stop_l"]):
                demand = 3 * int(level <= request["start_l"])
        measured = None if sensor == "lost" else fresh
        alarms = [
            code for code, active in (
                ("permit_lost", not scan.get("permit", True)),
                ("sensor_lost", sensor == "lost"),
                ("sensor_stale", sensor == "stale"),
                ("watchdog", watchdog),
            ) if active
        ]
        reset = scan.get("reset", False) and not alarms
        enabled = not alarms and (enabled or reset)
        if reset:
            blocked.clear()
        blocked.update(bit for bit, temp in zip((1, 2), winding) if temp >= request["trip_c"])
        faults = scan.get("pump_fault", 0) | sum(blocked)
        if not enabled:
            alarms.append("trip_latched")
        if blocked:
            alarms.append("thermal_trip")
        if scan.get("pump_fault"):
            alarms.append("pump_fault")
        manual = scan.get("manual_request")
        row, command = table[manual is None, demand, manual or 0, enabled, faults]
        if not _match(result["control"][i], {
            "at_ms": now, "sensor_l": measured, "pump_command": command, "vector": row,
            "auto_request": demand, "safety_ok": enabled, "thermal_mask": sum(blocked),
            "pump_fault": faults, "alarms": alarms,
        }):
            return False

        seq, offset = divmod(now, request["telemetry_ms"])
        if not offset:
            if scan.get("drop_packet"):
                missing.append(seq)
            else:
                packets.append({
                    "at_ms": now, "seq": seq, "pump_command": command,
                    "winding_c": winding, "sensor_l": measured, "alarms": alarms,
                })

        delivered, energy, speeds, temperatures = [], [], [], []
        for j, bit in enumerate((1, 2)):
            state = [1.0, angular_speed[j], angular_speed[j]**2, winding[j] - ambient, 0.0, 0.0]
            matrix = transition[int(bool(command & bit))]
            _, speed, _, rise, angle, joules = [math.sumprod(v, state) for v in matrix]
            delivered.append(angle * motor["displacement_l_per_rad"])
            energy.append(joules)
            speeds.append(speed)
            temperatures.append(ambient + rise)
        net = level + sum(delivered) - dt * scan["draw_l_s"]
        unserved = max(0.0, -net)
        spill = max(0.0, net - request["capacity_l"])
        step = result["plant"][i]
        if not _match(step, {
            "end_ms": now + request["sample_ms"], "speed_rad_s": speeds,
            "winding_c": temperatures, "pumped_l": delivered, "supply_j": energy,
            "tank_l": float(min(request["capacity_l"], max(0.0, net))),
            "unserved_l": unserved, "spill_l": spill,
        }):
            return False
        # Feed back the audited boundary samples to avoid shifting discrete trips by round-off.
        winding, angular_speed, level = step["winding_c"], step["speed_rad_s"], step["tank_l"]
        within_capacity &= step["spill_l"] == 0 and step["unserved_l"] == 0

    delivery = "unknown" if missing else "pass"
    return _match(result["telemetry"], {"packets": packets, "missing": missing}) and _match(
        result["assessment"], {
            "tank": "pass" if within_capacity else "rejected",
            "telemetry": delivery,
            "integration": delivery if within_capacity else "rejected",
        }
    )


def check(outputs, parameters):
    try:
        return set(outputs) == {"request", "result"} and _audit(outputs["request"], outputs["result"])
    except (KeyError, TypeError, ValueError, ArithmeticError, AttributeError):
        return False
