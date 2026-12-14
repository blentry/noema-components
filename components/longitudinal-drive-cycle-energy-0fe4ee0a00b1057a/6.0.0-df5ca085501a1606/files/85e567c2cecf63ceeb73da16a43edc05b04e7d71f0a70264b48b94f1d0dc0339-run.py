"""EPA UDDS longitudinal vehicle-energy replay using only Python stdlib."""

from __future__ import annotations

import hashlib
import math
from pathlib import Path
import runpy

SHARED = Path(__file__).resolve().parents[1] / "longitudinal-balance/resources/balance.py"
Balance = runpy.run_path(str(SHARED))["Balance"]
MPH_TO_MPS = 0.44704
UDDS_SHA256 = "cc9f3edf2f0626976a6552d9f5c88867e1805ed3f321df9ec943a3e0353687b6"


def _read_udds():
    asset = Path(__file__).resolve().parent / "resources" / "uddscol.txt"
    data = asset.read_bytes()
    if hashlib.sha256(data).hexdigest() != UDDS_SHA256:
        raise ValueError("bundled EPA UDDS asset digest does not match the pinned source")
    lines = data.decode("ascii").splitlines()
    trace = []
    for line in lines[2:]:
        fields = line.split()
        if len(fields) != 2:
            raise ValueError("EPA UDDS file has an unrecognized row")
        time_s, speed_mph = map(float, fields)
        trace.append((time_s, speed_mph * MPH_TO_MPS))
    if len(trace) < 2 or trace[0][0] != 0 or trace[-1][0] != 1369:
        raise ValueError("EPA UDDS time coverage differs from the pinned 0..1369 s trace")
    if any(right[0] <= left[0] for left, right in zip(trace, trace[1:])):
        raise ValueError("EPA UDDS timestamps must be strictly increasing")
    return trace


def _finite_number(value, name, minimum=None, *, strict=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be numeric")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    if minimum is not None and (value <= minimum if strict else value < minimum):
        raise ValueError(f"{name} is outside the supported range")
    return value


def _validate(request):
    if not isinstance(request, dict) or request.get("cycle_id") != "EPA_UDDS_1Hz":
        raise ValueError("request.cycle_id must be EPA_UDDS_1Hz")
    vehicle = request.get("vehicle")
    if not isinstance(vehicle, dict):
        raise ValueError("request.vehicle must be an object")
    checked = {
        "mass_kg": _finite_number(vehicle.get("mass_kg"), "vehicle.mass_kg", 0, strict=True),
        "rotating_mass_kg": _finite_number(vehicle.get("rotating_mass_kg", 0), "vehicle.rotating_mass_kg", 0),
        "rolling_resistance_coefficient": _finite_number(vehicle.get("rolling_resistance_coefficient"), "vehicle.rolling_resistance_coefficient", 0),
        "drag_area_m2": _finite_number(vehicle.get("drag_area_m2"), "vehicle.drag_area_m2", 0, strict=True),
        "air_density_kg_m3": _finite_number(vehicle.get("air_density_kg_m3"), "vehicle.air_density_kg_m3", 0, strict=True),
        "drive_efficiency": _finite_number(vehicle.get("drive_efficiency"), "vehicle.drive_efficiency", 0, strict=True),
        "regenerative_efficiency": _finite_number(vehicle.get("regenerative_efficiency"), "vehicle.regenerative_efficiency", 0),
        "max_drive_force_N": _finite_number(vehicle.get("max_drive_force_N"), "vehicle.max_drive_force_N", 0, strict=True),
        "max_drive_power_W": _finite_number(vehicle.get("max_drive_power_W"), "vehicle.max_drive_power_W", 0, strict=True),
        "max_regen_power_W": _finite_number(vehicle.get("max_regen_power_W"), "vehicle.max_regen_power_W", 0),
        "max_brake_force_N": _finite_number(vehicle.get("max_brake_force_N"), "vehicle.max_brake_force_N", 0, strict=True),
        "auxiliary_power_W": _finite_number(vehicle.get("auxiliary_power_W", 0), "vehicle.auxiliary_power_W", 0),
    }
    if checked["drive_efficiency"] > 1 or checked["regenerative_efficiency"] > 1:
        raise ValueError("drive and regenerative efficiencies must not exceed 1")
    grade = _finite_number(request.get("grade", 0), "grade")
    return checked, grade


def run(inputs, parameters):
    if not isinstance(inputs, dict) or set(inputs) != {"request", "balance"}:
        raise ValueError("inputs require request and its longitudinal balance model")
    request = inputs["request"]
    vehicle, grade = _validate(request)
    balance = Balance(inputs["balance"])
    balance.require_masses(vehicle["mass_kg"], vehicle["rotating_mass_kg"])
    trace = _read_udds()

    grade_angle = math.atan(grade)
    projection = math.sin(grade_angle)
    rolling_force = balance.weight_N * vehicle["rolling_resistance_coefficient"] * math.cos(grade_angle)
    distance_m = 0.0
    wheel_positive_j = 0.0
    recovered_battery_j = 0.0
    auxiliary_j = 0.0
    peak_drive_force_n = 0.0
    peak_drive_power_w = 0.0
    peak_brake_force_n = 0.0
    feasible = True
    violations = []

    for (t0, v0), (t1, v1) in zip(trace, trace[1:]):
        dt = t1 - t0
        midpoint_speed = 0.5 * (v0 + v1)
        acceleration = (v1 - v0) / dt
        distance = midpoint_speed * dt
        aero_force = 0.5 * vehicle["air_density_kg_m3"] * vehicle["drag_area_m2"] * midpoint_speed**2
        wheel_force = balance.wheel_force(acceleration, rolling_force + aero_force, projection)
        wheel_work, positive_work = balance.wheel_work(wheel_force, distance)
        peak_drive_force_n = max(peak_drive_force_n, max(0.0, wheel_force))
        drive_power = max(0.0, wheel_force * midpoint_speed)
        peak_drive_power_w = max(peak_drive_power_w, drive_power)
        peak_brake_force_n = max(peak_brake_force_n, max(0.0, -wheel_force))

        if wheel_force > vehicle["max_drive_force_N"] + 1e-7:
            feasible = False
            violations.append("maximum drive force exceeded")
        if drive_power > vehicle["max_drive_power_W"] + 1e-5:
            feasible = False
            violations.append("maximum drive power exceeded")
        if -wheel_force > vehicle["max_brake_force_N"] + 1e-7:
            feasible = False
            violations.append("maximum braking force exceeded")

        wheel_positive_j += positive_work
        if wheel_work < 0:
            recoverable = min(
                -wheel_work * vehicle["regenerative_efficiency"],
                vehicle["max_regen_power_W"] * dt,
            )
            recovered_battery_j += recoverable
        auxiliary_j += vehicle["auxiliary_power_W"] * dt
        distance_m += distance

    traction_battery_j = wheel_positive_j / vehicle["drive_efficiency"]
    net_battery_j = traction_battery_j + auxiliary_j - recovered_battery_j
    duration_s = trace[-1][0] - trace[0][0]
    result = {
        "cycle_id": request["cycle_id"],
        "cycle_sha256": UDDS_SHA256,
        "cycle_duration_s": duration_s,
        "distance_km": distance_m / 1000.0,
        "maximum_speed_mps": max(speed for _, speed in trace),
        "wheel_positive_traction_energy_Wh": wheel_positive_j / 3600.0,
        "battery_traction_energy_Wh": traction_battery_j / 3600.0,
        "battery_regeneration_energy_Wh": recovered_battery_j / 3600.0,
        "auxiliary_energy_Wh": auxiliary_j / 3600.0,
        "net_battery_energy_Wh": net_battery_j / 3600.0,
        "net_energy_kWh_per_100km": net_battery_j / 3_600_000.0 / (distance_m / 100_000.0),
        "peak_wheel_drive_force_N": peak_drive_force_n,
        "peak_wheel_drive_power_kW": peak_drive_power_w / 1000.0,
        "peak_braking_force_N": peak_brake_force_n,
        "cycle_feasible": feasible,
        "feasibility_violations": sorted(set(violations)),
        "model": {
            "longitudinal_force": "inertia + rolling + aerodynamic + grade",
            "interval_speed": "linear between adjacent one-second EPA target samples",
            "energy_boundary": "battery terminals, before thermal or charging losses",
        },
    }
    return {"result": result}
