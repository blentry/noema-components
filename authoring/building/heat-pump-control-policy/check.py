"""Independent checks for the heat-pump control schedule."""

from hashlib import sha256
import math
from pathlib import Path


CONTROL_KEYS = {
    "oveFan_activate",
    "oveFan_u",
    "oveHeaPumY_activate",
    "oveHeaPumY_u",
    "ovePum_activate",
    "ovePum_u",
    "oveTSet_activate",
    "oveTSet_u",
}


def check(outputs, parameters):
    try:
        request = outputs["request"]
        result = outputs["result"]
        if result["policy"] != {
            "implementation": "urn:noema:component:heat-pump-control-policy:3.0.0/delivery/policy",
            "digest": "sha256:" + sha256(Path(__file__).with_name("run.py").read_bytes()).hexdigest(),
        }:
            return False
        samples = request["samples"]
        schedule = result["schedule"]
        settings = {
            "occupied_setpoint_c": 20.0,
            "unoccupied_setback_c": 17.0,
            "deadband_c": 0.3,
            "proportional_gain_per_c": 0.5,
        }
        settings.update(parameters or {})
        for key in (
            "occupied_setpoint_c", "unoccupied_setback_c",
            "deadband_c", "proportional_gain_per_c",
        ):
            value = settings[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return False
            if not math.isfinite(float(value)):
                return False
        if not 5.0 <= settings["occupied_setpoint_c"] <= 35.0:
            return False
        if not 5.0 <= settings["unoccupied_setback_c"] <= 35.0:
            return False
        if settings["deadband_c"] < 0.0 or settings["proportional_gain_per_c"] < 0.0:
            return False
        if len(samples) != len(schedule) or not samples:
            return False
        if result.get("controller") != "proportional-zone-temperature":
            return False
        if result.get("units") != {
            "time_s": "s",
            "oveTSet_u": "K",
            "oveHeaPumY_u": "1",
            "oveFan_u": "1",
            "ovePum_u": "1",
        }:
            return False

        previous_time = None
        for sample, command in zip(samples, schedule):
            if isinstance(sample["time_s"], bool) or isinstance(
                sample["predicted_zone_temperature_c"], bool
            ):
                return False
            time_s = float(sample["time_s"])
            zone_temperature_c = float(sample["predicted_zone_temperature_c"])
            if not math.isfinite(time_s) or not math.isfinite(zone_temperature_c):
                return False
            if previous_time is None and time_s != 0.0:
                return False
            if previous_time is not None and time_s <= previous_time:
                return False
            previous_time = time_s

            controls = command["controls"]
            if set(controls) != CONTROL_KEYS or command["time_s"] != time_s:
                return False
            if not all(controls[key] is True for key in (
                "oveFan_activate", "oveHeaPumY_activate",
                "ovePum_activate", "oveTSet_activate",
            )):
                return False
            occupied = sample["occupied"]
            if not isinstance(occupied, bool):
                return False
            setpoint_c = settings[
                "occupied_setpoint_c" if occupied else "unoccupied_setback_c"
            ]
            expected_fraction = min(
                1.0,
                settings["proportional_gain_per_c"]
                * max(0.0, setpoint_c - zone_temperature_c - settings["deadband_c"]),
            )
            expected_running = expected_fraction > 0.0
            if not math.isclose(controls["oveTSet_u"], setpoint_c + 273.15, abs_tol=1e-9):
                return False
            if not math.isclose(controls["oveHeaPumY_u"], expected_fraction, abs_tol=1e-9):
                return False
            if not math.isclose(controls["oveFan_u"], float(expected_running), abs_tol=1e-9):
                return False
            if not math.isclose(controls["ovePum_u"], float(expected_running), abs_tol=1e-9):
                return False
            if not 0.0 <= controls["oveHeaPumY_u"] <= 1.0:
                return False
            if not 0.0 <= controls["oveTSet_u"] - 273.15 <= 35.0:
                return False
        return True
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
