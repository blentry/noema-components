"""Independently integrate each continuous initial-state and forcing basis."""

from math import isfinite

import numpy as np
from scipy.integrate import solve_ivp


def matrix(value, shape):
    array = np.asarray(value, dtype=object)
    if array.shape != shape or not all(type(v) in (int, float) and isfinite(v) for v in array.flat):
        raise ValueError("Invalid finite matrix")
    return array.astype(float)


def check(outputs, parameters):
    try:
        req, value = parameters["inputs"]["request"], outputs["result"]
        dt, units, channels = req["dt_s"], req["state_units"], req["channels"]
        inputs = {ch["name"]: ch["unit"] for ch in channels}
        if (
            type(dt) not in (int, float) or not isfinite(dt) or dt <= 0 or req["hold"] != "zoh"
            or not units or not channels or len(inputs) != len(channels)
            or not all(isinstance(s, str) and s.strip() for s in (*units, *inputs, *inputs.values(), *req["conditions"]))
            or any(value[k] != req[k] for k in ("dt_s", "hold", "state_units", "conditions"))
            or value["channel_units"] != inputs or set(value["G"]) != inputs.keys()
        ):
            return False
        n = len(units)
        a = matrix(req["A"], (n, n))

        def agrees(initial, forcing, actual):
            flow = solve_ivp(lambda t, x: a @ x + forcing, (0, dt), initial,
                             method="DOP853", atol=1e-13, rtol=1e-12)
            return flow.success and np.allclose(flow.y[:, -1], actual, rtol=2e-9, atol=2e-11)

        f = matrix(value["F"], (n, n))
        zero = np.zeros(n)
        for i, start in enumerate(np.eye(n)):
            if not agrees(start, zero, f[:, i]):
                return False
        for channel in channels:
            force = matrix(channel["column"], (n,))
            g = matrix(value["G"][channel["name"]], (n,))
            if not agrees(zero, force, g):
                return False
        return True
    except (KeyError, ValueError, TypeError, IndexError, ArithmeticError):
        return False
