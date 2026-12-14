"""Fixed incoming controller, SI units, 0.005 s sample interval."""


def init():
    return 0.0


def step(state, time_s, reference, measured_position):
    u = 16.0 * (reference - measured_position) - 300.0 * (measured_position - state)
    return measured_position, min(5.0, max(-5.0, u))
