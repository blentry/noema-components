"""Independently recompute the sampled plant, command queue, and actuator fault."""

from __future__ import annotations

import math


def check(outputs: dict, parameters: dict) -> bool:
    try:
        request = outputs["request"]
        result = outputs["result"]
        period = float(request["sample_period_s"])
        time_constant = float(request["time_constant_s"])
        plant_gain = float(request["steady_gain_rad_s_per_v"])
        controller_gain = float(request["proportional_gain_v_per_rad_s"])
        setpoint = float(request["setpoint_rad_s"])
        count = int(request["sample_count"])
        delay = int(request["command_delay_samples"])
        failure = request["failure"]
        if (
            period <= 0
            or time_constant <= 0
            or plant_gain <= 0
            or controller_gain <= 0
            or count <= 0
            or delay < 0
        ):
            return False
        if failure["mode"] not in ("none", "stuck_zero"):
            return False
        if failure["mode"] == "stuck_zero" and not (
            0 <= int(failure["at_sample"]) < count
        ):
            return False
        if (
            len(result["time_s"]) != count + 1
            or len(result["command_v"]) != count
            or len(result["applied_command_v"]) != count
            or len(result["tracking_error_rad_s"]) != count + 1
            or len(result["speed_rad_s"]) != count + 1
        ):
            return False

        decay = math.exp(-period / time_constant)
        input_factor = plant_gain * (1.0 - decay)
        speed = [0.0]
        commands = []
        applied_commands = []
        for sample in range(count):
            command = controller_gain * (setpoint - speed[-1])
            commands.append(command)
            delayed_index = sample - delay
            applied = commands[delayed_index] if delayed_index >= 0 else 0.0
            if failure["mode"] == "stuck_zero" and sample >= int(failure["at_sample"]):
                applied = 0.0
            applied_commands.append(applied)
            speed.append(decay * speed[-1] + input_factor * applied)

        close = lambda actual, expected: math.isclose(
            float(actual), float(expected), rel_tol=1e-11, abs_tol=1e-12
        )
        return (
            all(
                math.isclose(float(time), index * period, rel_tol=0, abs_tol=1e-14)
                for index, time in enumerate(result["time_s"])
            )
            and all(close(actual, expected) for actual, expected in zip(result["speed_rad_s"], speed))
            and all(close(actual, expected) for actual, expected in zip(result["command_v"], commands))
            and all(close(actual, expected) for actual, expected in zip(result["applied_command_v"], applied_commands))
            and all(
                close(actual, setpoint - expected)
                for actual, expected in zip(result["tracking_error_rad_s"], speed)
            )
            and close(result["final_speed_rad_s"], speed[-1])
            and result["failure_mode"] == failure["mode"]
            and result["failure_at_sample"] == failure["at_sample"]
            and result["delay_samples"] == delay
            and result["request"] == request
        )
    except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError):
        return False
