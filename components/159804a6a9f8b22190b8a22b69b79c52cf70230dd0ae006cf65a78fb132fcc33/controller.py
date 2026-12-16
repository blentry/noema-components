"""Discrete two-input controller. The bound program embeds LAW below."""

from math import isfinite, sumprod

LAW = None


def init():
    return (0.0,) * len(LAW["A"])


def step(state, time_s, reference, measured_position):
    v = (reference, measured_position)
    command = sumprod(LAW["C"], state) + sumprod(LAW["D"], v)
    next_state = tuple(
        sumprod(a, state) + sumprod(b, v)
        for a, b in zip(LAW["A"], LAW["B"], strict=True)
    )
    if not all(map(isfinite, (*next_state, command))):
        raise ValueError("Nonfinite state or command")
    limit = LAW["limit"]
    return next_state, max(-limit, min(limit, command))
