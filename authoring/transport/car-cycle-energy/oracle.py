"""Independent UDDS reference integrator, intentionally separate from run.py."""

import hashlib
import math
from pathlib import Path

G = 9.80665
MPH_MPS = 0.44704
PINNED_SHA256 = "cc9f3edf2f0626976a6552d9f5c88867e1805ed3f321df9ec943a3e0353687b6"


def _reference(request):
    file_path = Path(__file__).resolve().parent / "resources" / "uddscol.txt"
    raw = file_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINNED_SHA256:
        raise ValueError("reference UDDS bytes fail the pinned digest")
    rows = [line.split() for line in raw.decode("ascii").splitlines()[2:]]
    times = [float(row[0]) for row in rows]
    speeds = [float(row[1]) * MPH_MPS for row in rows]
    car = request["vehicle"]
    grade_angle = math.atan(request.get("grade", 0.0))
    body_mass = car["mass_kg"]
    inertial_mass = body_mass + car.get("rotating_mass_kg", 0.0)
    road_constant = body_mass * G * car["rolling_resistance_coefficient"] * math.cos(grade_angle)
    road_constant += body_mass * G * math.sin(grade_angle)

    positive_work = []
    returned_energy = []
    auxiliary_energy = []
    drive_peak = 0.0
    drive_force_peak = 0.0
    brake_peak = 0.0
    failures = set()
    travelled = []
    for index in range(len(times) - 1):
        duration = times[index + 1] - times[index]
        average_speed = (speeds[index + 1] + speeds[index]) / 2.0
        acceleration = (speeds[index + 1] - speeds[index]) / duration
        distance = average_speed * duration
        road_force = road_constant + 0.5 * car["air_density_kg_m3"] * car["drag_area_m2"] * average_speed**2
        net_force = road_force + inertial_mass * acceleration
        work = net_force * distance
        drive_power = max(0.0, work / duration)
        drive_force_peak = max(drive_force_peak, max(0.0, net_force))
        drive_peak = max(drive_peak, drive_power)
        brake_peak = max(brake_peak, max(0.0, -net_force))
        if net_force > car["max_drive_force_N"] + 1e-7:
            failures.add("maximum drive force exceeded")
        if drive_power > car["max_drive_power_W"] + 1e-5:
            failures.add("maximum drive power exceeded")
        if net_force < -car["max_brake_force_N"] - 1e-7:
            failures.add("maximum braking force exceeded")
        positive_work.append(max(0.0, work))
        returned_energy.append(min(
            max(0.0, -work) * car["regenerative_efficiency"],
            car["max_regen_power_W"] * duration,
        ))
        auxiliary_energy.append(car.get("auxiliary_power_W", 0.0) * duration)
        travelled.append(distance)

    wheel_j = math.fsum(positive_work)
    regen_j = math.fsum(returned_energy)
    aux_j = math.fsum(auxiliary_energy)
    battery_drive_j = wheel_j / car["drive_efficiency"]
    net_j = battery_drive_j + aux_j - regen_j
    distance_m = math.fsum(travelled)
    return {
        "cycle_id": request["cycle_id"],
        "cycle_sha256": PINNED_SHA256,
        "cycle_duration_s": times[-1] - times[0],
        "distance_km": distance_m / 1000.0,
        "maximum_speed_mps": max(speeds),
        "wheel_positive_traction_energy_Wh": wheel_j / 3600.0,
        "battery_traction_energy_Wh": battery_drive_j / 3600.0,
        "battery_regeneration_energy_Wh": regen_j / 3600.0,
        "auxiliary_energy_Wh": aux_j / 3600.0,
        "net_battery_energy_Wh": net_j / 3600.0,
        "net_energy_kWh_per_100km": net_j / 3_600_000.0 / (distance_m / 100_000.0),
        "peak_wheel_drive_force_N": drive_force_peak,
        "peak_wheel_drive_power_kW": drive_peak / 1000.0,
        "peak_braking_force_N": brake_peak,
        "cycle_feasible": not failures,
    }


def check(outputs, parameters):
    """Check case references and results against a separately computed cycle integral."""
    try:
        request = parameters["inputs"]["request"]
        reference = parameters["reference"]
        result = outputs["result"]
        if "request" in outputs and outputs["request"] != request:
            return False
        calculated = _reference(request)
        atol = float(parameters.get("atol", 1e-7))
        rtol = float(parameters.get("rtol", 1e-8))
        for key, expected_value in calculated.items():
            if key not in reference or key not in result:
                return False
            if isinstance(expected_value, bool):
                if reference[key] is not expected_value or result[key] is not expected_value:
                    return False
            elif isinstance(expected_value, str):
                if reference[key] != expected_value or result[key] != expected_value:
                    return False
            else:
                scale = atol + rtol * abs(expected_value)
                if abs(float(reference[key]) - expected_value) > scale:
                    return False
                if abs(float(result[key]) - expected_value) > scale:
                    return False
        return True
    except (KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError, OSError):
        return False
