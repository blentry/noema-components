"""Create a bounded heat-pump control schedule from predicted zone conditions."""

from hashlib import sha256
import math
from pathlib import Path


DEFAULT_PARAMETERS = {
    "occupied_setpoint_c": 20.0,
    "unoccupied_setback_c": 17.0,
    "deadband_c": 0.3,
    "proportional_gain_per_c": 0.5,
}


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    return value


def _settings(parameters):
    settings = dict(DEFAULT_PARAMETERS)
    settings.update(parameters or {})
    occupied = _number(settings["occupied_setpoint_c"], "occupied_setpoint_c")
    setback = _number(settings["unoccupied_setback_c"], "unoccupied_setback_c")
    deadband = _number(settings["deadband_c"], "deadband_c")
    gain = _number(settings["proportional_gain_per_c"], "proportional_gain_per_c")
    if not 5.0 <= occupied <= 35.0 or not 5.0 <= setback <= 35.0:
        raise ValueError("BOPTEST operative temperature setpoints must be 5 to 35 °C")
    if deadband < 0.0 or gain < 0.0:
        raise ValueError("deadband and proportional gain must be non-negative")
    return occupied, setback, deadband, gain


def run(inputs, parameters):
    request = inputs["request"]
    samples = request.get("samples")
    if not isinstance(samples, list) or not samples:
        raise ValueError("request.samples must be a non-empty list")

    occupied_setpoint, setback, deadband, gain = _settings(parameters)
    schedule = []
    previous_time = None

    for sample in samples:
        time_s = _number(sample.get("time_s"), "time_s")
        zone_temperature_c = _number(
            sample.get("predicted_zone_temperature_c"),
            "predicted_zone_temperature_c",
        )
        occupied = sample.get("occupied")
        if not isinstance(occupied, bool):
            raise ValueError("occupied must be a boolean")
        if previous_time is None and time_s != 0.0:
            raise ValueError("the first sample must be at time_s 0")
        if previous_time is not None and time_s <= previous_time:
            raise ValueError("sample times must be strictly increasing")
        previous_time = time_s

        setpoint_c = occupied_setpoint if occupied else setback
        temperature_deficit_c = max(
            0.0, setpoint_c - zone_temperature_c - deadband
        )
        compressor_fraction = min(1.0, gain * temperature_deficit_c)
        running = compressor_fraction > 0.0
        schedule.append(
            {
                "time_s": time_s,
                "controls": {
                    "oveFan_activate": True,
                    "oveFan_u": 1.0 if running else 0.0,
                    "oveHeaPumY_activate": True,
                    "oveHeaPumY_u": compressor_fraction,
                    "ovePum_activate": True,
                    "ovePum_u": 1.0 if running else 0.0,
                    "oveTSet_activate": True,
                    "oveTSet_u": setpoint_c + 273.15,
                },
            }
        )

    return {
        "result": {
            "controller": "proportional-zone-temperature",
            "policy": {
                "implementation": "urn:noema:component:heat-pump-control-policy:3.0.0/delivery/policy",
                "digest": "sha256:" + sha256(Path(__file__).read_bytes()).hexdigest(),
            },
            "schedule": schedule,
            "units": {
                "time_s": "s",
                "oveTSet_u": "K",
                "oveHeaPumY_u": "1",
                "oveFan_u": "1",
                "ovePum_u": "1",
            },
        }
    }
