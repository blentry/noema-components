"""One zero-order hold of a real linear system, in the supplied coordinates."""

from math import isfinite

import numpy as np
from scipy.linalg import expm


def _label(value):
    return isinstance(value, str) and value.strip() == value and bool(value)


def _number(value):
    return type(value) in (float, int) and isfinite(value)


def _column(data, n):
    return isinstance(data, list) and len(data) == n and all(map(_number, data))


def transition(request):
    """Return F and the named columns G in x_next = F x + sum(G[name] u[name])."""
    if set(request) != {"A", "dt_s", "hold", "state_units", "channels", "conditions"}:
        raise ValueError("Expected A, dt_s, hold, state_units, channels and conditions")
    dt = request["dt_s"]
    if request["hold"] != "zoh" or not _number(dt) or dt <= 0:
        raise ValueError("Use a zero-order hold with a positive finite period in seconds")
    units, assumptions = request["state_units"], request["conditions"]
    if not isinstance(units, list) or not units or not all(map(_label, units)):
        raise ValueError("Supply one nonempty unit per state")
    if not isinstance(assumptions, list) or not all(map(_label, assumptions)):
        raise ValueError("Expected a list of nonempty conditions")
    n, a = len(units), request["A"]
    if not isinstance(a, list) or len(a) != n or not all(_column(row, n) for row in a):
        raise ValueError("A must be finite and square in state order")
    channels = request["channels"]
    if not isinstance(channels, list) or not channels:
        raise ValueError("Supply at least one input channel")
    inputs = {}
    for channel in channels:
        if not isinstance(channel, dict) or set(channel) != {"name", "unit", "column"}:
            raise ValueError("Expected name, unit and column for each channel")
        name = channel["name"]
        if not _label(name) or name in inputs or not _label(channel["unit"]):
            raise ValueError("Supply distinct channel names and nonempty units")
        if not _column(channel["column"], n):
            raise ValueError(f"Expected one finite coefficient per state for {name}")
        inputs[name] = channel

    # Append constant inputs as states with zero derivatives. Singular A is valid.
    names = sorted(inputs)
    block = np.zeros((n + len(names), n + len(names)))
    block[:n, :n] = a
    for j, name in enumerate(names, n):
        block[:n, j] = inputs[name]["column"]
    step = expm(dt * block)[:n]
    if not np.all(np.isfinite(step)):
        raise ValueError("Nonfinite state transition")
    return {
        "dt_s": dt, "hold": "zoh", "conditions": assumptions.copy(), "state_units": units.copy(),
        "channel_units": {name: inputs[name]["unit"] for name in names},
        "F": step[:, :n].tolist(),
        "G": {name: step[:, j].tolist() for j, name in enumerate(names, n)},
    }
