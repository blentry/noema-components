"""Independent cycle-data, feasibility, and energy-accounting checks."""

import hashlib
import math
from pathlib import Path

PINNED_SHA256 = "cc9f3edf2f0626976a6552d9f5c88867e1805ed3f321df9ec943a3e0353687b6"
MPH_MPS = 0.44704


def check(outputs, parameters):
    try:
        if "request" in outputs:
            request = outputs["request"]
            expected_inputs = parameters.get("inputs")
            if expected_inputs is not None and request != expected_inputs.get("request"):
                return False
        else:
            request = parameters["inputs"]["request"]
        result = outputs["result"]
        if request["cycle_id"] != "EPA_UDDS_1Hz":
            return False

        asset = Path(__file__).resolve().parent / "resources" / "uddscol.txt"
        raw = asset.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if digest != PINNED_SHA256 or result["cycle_sha256"] != digest:
            return False
        rows = [line.split() for line in raw.decode("ascii").splitlines()[2:]]
        time_values = [float(row[0]) for row in rows]
        speeds = [float(row[1]) * MPH_MPS for row in rows]
        if len(time_values) != 1370 or time_values[0] != 0 or time_values[-1] != 1369:
            return False
        if not math.isclose(result["cycle_duration_s"], time_values[-1], abs_tol=1e-9):
            return False
        if not math.isclose(result["maximum_speed_mps"], max(speeds), rel_tol=1e-10, abs_tol=1e-9):
            return False

        distance = math.fsum(
            0.5 * (v0 + v1) * (t1 - t0)
            for (t0, v0), (t1, v1) in zip(zip(time_values, speeds), zip(time_values[1:], speeds[1:]))
        )
        if not math.isclose(result["distance_km"], distance / 1000.0, rel_tol=1e-10, abs_tol=1e-9):
            return False
        vehicle = request["vehicle"]
        body_mass = vehicle["mass_kg"]
        inertial_mass = body_mass + vehicle.get("rotating_mass_kg", 0.0)
        grade_angle = math.atan(request.get("grade", 0.0))
        rolling_force = body_mass * 9.80665 * vehicle["rolling_resistance_coefficient"] * math.cos(grade_angle)
        grade_force = body_mass * 9.80665 * math.sin(grade_angle)
        peak_drive_force = 0.0
        peak_drive_power = 0.0
        peak_braking_force = 0.0
        positive_j = recovered_j = 0.0
        violations = set()
        for (t0, v0), (t1, v1) in zip(zip(time_values, speeds), zip(time_values[1:], speeds[1:])):
            duration = t1 - t0
            speed = 0.5 * (v0 + v1)
            acceleration = (v1 - v0) / duration
            road_force = rolling_force + 0.5 * vehicle["air_density_kg_m3"] * vehicle["drag_area_m2"] * speed**2 + grade_force
            required_force = inertial_mass * acceleration + road_force
            drive_force = max(0.0, required_force)
            drive_power = drive_force * speed
            braking_force = max(0.0, -required_force)
            positive_j += drive_power * duration
            recovered_j += duration * min(
                braking_force * speed * vehicle["regenerative_efficiency"], vehicle["max_regen_power_W"]
            )
            peak_drive_force = max(peak_drive_force, drive_force)
            peak_drive_power = max(peak_drive_power, drive_power)
            peak_braking_force = max(peak_braking_force, braking_force)
            if drive_force > vehicle["max_drive_force_N"] + 1e-7:
                violations.add("maximum drive force exceeded")
            if drive_power > vehicle["max_drive_power_W"] + 1e-5:
                violations.add("maximum drive power exceeded")
            if braking_force > vehicle["max_brake_force_N"] + 1e-7:
                violations.add("maximum braking force exceeded")
        if not math.isclose(result["peak_wheel_drive_force_N"], peak_drive_force, rel_tol=1e-10, abs_tol=1e-7):
            return False
        if not math.isclose(result["peak_wheel_drive_power_kW"], peak_drive_power / 1000.0, rel_tol=1e-10, abs_tol=1e-9):
            return False
        if not math.isclose(result["peak_braking_force_N"], peak_braking_force, rel_tol=1e-10, abs_tol=1e-7):
            return False
        if result["cycle_feasible"] != (not violations):
            return False
        if result["feasibility_violations"] != sorted(violations):
            return False
        energies_j = {
            "wheel_positive_traction_energy_Wh": positive_j,
            "battery_traction_energy_Wh": positive_j / vehicle["drive_efficiency"],
            "battery_regeneration_energy_Wh": recovered_j,
            "auxiliary_energy_Wh": vehicle.get("auxiliary_power_W", 0.0) * time_values[-1],
        }
        for name, value in energies_j.items():
            if not math.isclose(result[name], value / 3600, rel_tol=1e-10, abs_tol=1e-8):
                return False
        if not all(math.isfinite(result[k]) and result[k] >= 0 for k in energies_j):
            return False
        battery_balance = (
            result["battery_traction_energy_Wh"]
            + result["auxiliary_energy_Wh"]
            - result["battery_regeneration_energy_Wh"]
        )
        if not math.isclose(result["net_battery_energy_Wh"], battery_balance, rel_tol=1e-10, abs_tol=1e-8):
            return False
        expected_rate = result["net_battery_energy_Wh"] / 1000.0 / (distance / 100000.0)
        if not math.isclose(result["net_energy_kWh_per_100km"], expected_rate, rel_tol=1e-10, abs_tol=1e-8):
            return False

        if result["cycle_feasible"] and result["feasibility_violations"]:
            return False
        if result["cycle_feasible"]:
            if result["peak_wheel_drive_power_kW"] > vehicle["max_drive_power_W"] / 1000.0 + 1e-8:
                return False
            if result["peak_braking_force_N"] > vehicle["max_brake_force_N"] + 1e-7:
                return False
        return True
    except (KeyError, TypeError, ValueError, IndexError, OverflowError, ZeroDivisionError, OSError):
        return False
