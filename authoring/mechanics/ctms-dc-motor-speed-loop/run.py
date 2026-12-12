"""Continuous PID speed-loop simulation for the CTMS DC motor model."""

from __future__ import annotations

import math

import numpy as np
from scipy.integrate import solve_ivp


DEFAULT_REQUEST = {
    "plant": {"J": 0.01, "b": 0.1, "K": 0.01, "R": 1.0, "L": 0.5},
    "pid": {"Kp": 100.0, "Ki": 200.0, "Kd": 10.0},
    "setpoint_rad_s": 1.0,
    "stop_time_s": 5.0,
    "report_step_s": 0.01,
}


def _request(inputs: dict) -> dict:
    request = inputs["request"]
    values = _normalized_request(request)
    return values


def _normalized_request(request: dict) -> dict:
    values = {**DEFAULT_REQUEST, **request}
    values["plant"] = {**DEFAULT_REQUEST["plant"], **request.get("plant", {})}
    values["pid"] = {**DEFAULT_REQUEST["pid"], **request.get("pid", {})}
    if values["stop_time_s"] <= 0 or values["report_step_s"] <= 0:
        raise ValueError("stop_time_s and report_step_s must be positive")
    if any(values["plant"][name] <= 0 for name in ("J", "R", "L")):
        raise ValueError("J, R, and L must be positive")
    return values


def _summarize(times: np.ndarray, speed: np.ndarray, setpoint: float) -> dict:
    peak_index = int(np.argmax(speed)) if setpoint >= 0 else int(np.argmin(speed))
    peak_speed = float(speed[peak_index])
    magnitude = abs(setpoint)
    if magnitude == 0:
        rise_time = None
        overshoot_percent = 0.0
        settling_time = 0.0 if np.all(np.abs(speed) <= 1e-12) else None
    else:
        normalized = speed / setpoint
        lower_crossings = np.flatnonzero(normalized >= 0.1)
        crossings = np.flatnonzero(normalized >= 0.9)
        rise_time = (
            float(times[crossings[0]] - times[lower_crossings[0]])
            if crossings.size and lower_crossings.size
            else None
        )
        overshoot_percent = max(0.0, (peak_speed / setpoint - 1.0) * 100.0)
        outside = np.flatnonzero(np.abs(speed - setpoint) > 0.02 * magnitude)
        settling_time = (
            float(times[outside[-1] + 1])
            if outside.size and outside[-1] + 1 < len(times)
            else (0.0 if not outside.size else None)
        )
    return {
        "peak_speed_rad_s": peak_speed,
        "peak_time_s": float(times[peak_index]),
        "rise_time_10_90_s": rise_time,
        "overshoot_percent": float(overshoot_percent),
        "settling_time_2pct_s": settling_time,
        "speed_at_stop_rad_s": float(speed[-1]),
        "steady_state_error_at_stop_rad_s": float(setpoint - speed[-1]),
    }


def run(inputs: dict, parameters: dict) -> dict:
    request = _request(inputs)
    plant, pid = request["plant"], request["pid"]
    inertia, damping, torque_constant = plant["J"], plant["b"], plant["K"]
    resistance, inductance = plant["R"], plant["L"]
    kp, ki, kd = pid["Kp"], pid["Ki"], pid["Kd"]
    setpoint = float(request["setpoint_rad_s"])
    stop_time = float(request["stop_time_s"])
    report_step = float(request["report_step_s"])

    # States are angular speed, armature current, and accumulated speed error.
    # A step through Kd*s gives an initial current jump Kd*r/L.
    initial_state = [0.0, kd * setpoint / inductance, 0.0]

    def motor_equations(_time: float, state: np.ndarray) -> list[float]:
        speed, current, accumulated_error = state
        speed_rate = (torque_constant * current - damping * speed) / inertia
        error = setpoint - speed
        voltage = kp * error + ki * accumulated_error - kd * speed_rate
        current_rate = (
            voltage - resistance * current - torque_constant * speed
        ) / inductance
        return [speed_rate, current_rate, error]

    count = int(math.ceil(stop_time / report_step))
    times = np.linspace(0.0, stop_time, count + 1)
    solution = solve_ivp(
        motor_equations,
        (0.0, stop_time),
        initial_state,
        t_eval=times,
        rtol=2e-10,
        atol=2e-12,
        max_step=min(report_step / 4.0, stop_time / 100.0),
    )
    if not solution.success:
        raise RuntimeError(f"motor simulation failed: {solution.message}")

    speed = solution.y[0]
    response = {
        "time_s": [float(value) for value in times],
        "speed_rad_s": [float(value) for value in speed],
        **_summarize(times, speed, setpoint),
    }
    response["parameters"] = {
        "plant": plant,
        "pid": pid,
        "setpoint_rad_s": setpoint,
        "stop_time_s": stop_time,
        "report_step_s": report_step,
    }
    return {"result": response}
