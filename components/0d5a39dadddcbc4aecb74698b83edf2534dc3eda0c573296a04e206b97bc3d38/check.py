"""Independent transfer-function check for the CTMS motor loop."""

from __future__ import annotations

import numpy as np
from scipy import signal




def _expected_metrics(times: np.ndarray, speed: np.ndarray, setpoint: float) -> dict:
    peak_index = int(np.argmax(speed)) if setpoint >= 0 else int(np.argmin(speed))
    if setpoint == 0:
        return {
            "peak_speed_rad_s": float(speed[peak_index]),
            "peak_time_s": float(times[peak_index]),
            "rise_time_10_90_s": None,
            "overshoot_percent": 0.0,
            "settling_time_2pct_s": 0.0 if np.max(np.abs(speed)) <= 1e-12 else None,
            "speed_at_stop_rad_s": float(speed[-1]),
            "steady_state_error_at_stop_rad_s": 0.0 - float(speed[-1]),
        }
    fraction = speed / setpoint
    low = np.flatnonzero(fraction >= 0.1)
    high = np.flatnonzero(fraction >= 0.9)
    outside = np.flatnonzero(np.abs(speed - setpoint) > 0.02 * abs(setpoint))
    return {
        "peak_speed_rad_s": float(speed[peak_index]),
        "peak_time_s": float(times[peak_index]),
        "rise_time_10_90_s": (
            float(times[high[0]] - times[low[0]]) if low.size and high.size else None
        ),
        "overshoot_percent": max(
            0.0, (float(speed[peak_index]) / setpoint - 1.0) * 100.0
        ),
        "settling_time_2pct_s": (
            float(times[outside[-1] + 1])
            if outside.size and outside[-1] + 1 < len(times)
            else (0.0 if not outside.size else None)
        ),
        "speed_at_stop_rad_s": float(speed[-1]),
        "steady_state_error_at_stop_rad_s": setpoint - float(speed[-1]),
    }


def check(outputs: dict, parameters: dict) -> bool:
    try:
        submitted = outputs["request"]
        request = {
            "plant": {"J": 0.01, "b": 0.1, "K": 0.01, "R": 1.0, "L": 0.5, **submitted.get("plant", {})},
            "pid": {"Kp": 100.0, "Ki": 200.0, "Kd": 10.0, **submitted.get("pid", {})},
            "setpoint_rad_s": submitted.get("setpoint_rad_s", 1.0),
            "stop_time_s": submitted.get("stop_time_s", 5.0),
            "report_step_s": submitted.get("report_step_s", 0.01),
        }
        result = outputs["result"]
        reported_parameters = result["parameters"]
        if reported_parameters != {
            "plant": request["plant"],
            "pid": request["pid"],
            "setpoint_rad_s": float(request["setpoint_rad_s"]),
            "stop_time_s": float(request["stop_time_s"]),
            "report_step_s": float(request["report_step_s"]),
        }:
            return False
        plant = {"J": 0.01, "b": 0.1, "K": 0.01, "R": 1.0, "L": 0.5}
        plant.update(request.get("plant", {}))
        pid = {"Kp": 100.0, "Ki": 200.0, "Kd": 10.0}
        pid.update(request.get("pid", {}))
        j, b, k, resistance, inductance = (
            plant["J"], plant["b"], plant["K"], plant["R"], plant["L"]
        )
        kp, ki, kd = pid["Kp"], pid["Ki"], pid["Kd"]
        setpoint = float(request["setpoint_rad_s"])
        report_step = float(request["report_step_s"])
        stop_time = float(request["stop_time_s"])
        if report_step <= 0 or stop_time <= 0 or min(j, resistance, inductance) <= 0:
            return False

        # P(s) = K / ((Js+b)(Ls+R)+K²). Close the loop with
        # (Kd*s² + Kp*s + Ki)/s and compare the full sampled response.
        plant_denominator = np.array(
            [j * inductance, j * resistance + b * inductance, b * resistance + k**2, 0.0]
        )
        controller_numerator = np.array([k * kd, k * kp, k * ki])
        closed_denominator = plant_denominator.copy()
        closed_denominator[-3:] += controller_numerator
        system = signal.TransferFunction(
            setpoint * controller_numerator, closed_denominator
        )
        times = np.asarray(result["time_s"], dtype=float)
        count = int(np.ceil(stop_time / report_step))
        expected_times = np.linspace(0.0, stop_time, count + 1)
        if not np.array_equal(times, expected_times):
            return False
        reference_times, reference_speed = signal.step(system, T=times)
        if not np.array_equal(times, reference_times):
            return False
        actual_speed = np.asarray(result["speed_rad_s"], dtype=float)
        if actual_speed.shape != reference_speed.shape:
            return False
        if not np.allclose(actual_speed, reference_speed, rtol=2e-6, atol=2e-8):
            return False

        metrics = _expected_metrics(times, reference_speed, setpoint)
        for name, expected in metrics.items():
            actual = result[name]
            if expected is None:
                if actual is not None:
                    return False
            elif not np.isclose(float(actual), expected, rtol=2e-6, atol=2e-8):
                return False
        return True
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
