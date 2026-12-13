"""Sampled motor-speed loop with command delay and actuator fault injection."""

from __future__ import annotations

import math


DEFAULT_REQUEST = {
    "sample_period_s": 0.01,
    "time_constant_s": 0.05,
    "steady_gain_rad_s_per_v": 1.0,
    "proportional_gain_v_per_rad_s": 2.0,
    "setpoint_rad_s": 1.0,
    "sample_count": 20,
    "command_delay_samples": 0,
    "failure": {"mode": "none", "at_sample": None},
}


def run(inputs: dict, parameters: dict) -> dict:
    request = {**DEFAULT_REQUEST, **inputs["request"]}
    request["failure"] = {
        **DEFAULT_REQUEST["failure"],
        **request.get("failure", {}),
    }
    period = float(request["sample_period_s"])
    time_constant = float(request["time_constant_s"])
    plant_gain = float(request["steady_gain_rad_s_per_v"])
    controller_gain = float(request["proportional_gain_v_per_rad_s"])
    setpoint = float(request["setpoint_rad_s"])
    sample_count = int(request["sample_count"])
    delay = int(request["command_delay_samples"])
    failure = request["failure"]

    if (
        min(period, time_constant, plant_gain, controller_gain, sample_count) <= 0
        or sample_count != request["sample_count"]
        or delay < 0
    ):
        raise ValueError(
            "positive sample period, time constant, plant gain, controller gain, "
            "and integer sample count are required, with a nonnegative delay"
        )
    if failure["mode"] not in ("none", "stuck_zero"):
        raise ValueError("failure mode must be none or stuck_zero")
    if failure["mode"] == "stuck_zero" and not (
        0 <= int(failure["at_sample"]) < sample_count
    ):
        raise ValueError("fault sample must be within the simulated command samples")

    decay = math.exp(-period / time_constant)
    input_factor = plant_gain * (1.0 - decay)
    times = [0.0]
    speed = [0.0]
    commands = []
    applied_commands = []

    for sample in range(sample_count):
        command = controller_gain * (setpoint - speed[-1])
        commands.append(command)

        delayed_index = sample - delay
        if delayed_index < 0:
            applied = 0.0
        else:
            applied = commands[delayed_index]
        if failure["mode"] == "stuck_zero" and sample >= int(failure["at_sample"]):
            applied = 0.0

        applied_commands.append(applied)
        speed.append(decay * speed[-1] + input_factor * applied)
        times.append((sample + 1) * period)

    return {
        "result": {
            "time_s": times,
            "speed_rad_s": speed,
            "command_v": commands,
            "applied_command_v": applied_commands,
            "tracking_error_rad_s": [setpoint - value for value in speed],
            "final_speed_rad_s": speed[-1],
            "failure_mode": failure["mode"],
            "failure_at_sample": failure["at_sample"],
            "delay_samples": delay,
            "request": request,
        }
    }
