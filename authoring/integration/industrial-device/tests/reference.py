"""Independent smooth-segment reference, given a hand-derived command schedule."""

from math import fsum


def _advance(state, motor, enabled, dt, subdivisions):
    # Direct equations of motion, winding heat rate, flow and electrical power.
    # No controller, interlock table, closed-form solution or matrix exponential.
    def derivative(values):
        speed, rise, _, _ = values
        voltage = motor["supply_v"]
        torque = motor["torque_nm_per_a"]
        resistance = motor["resistance_ohm"]
        current = (voltage - torque * speed) / resistance if enabled else 0.0
        return (
            (torque * current - motor["drag_nm_s_per_rad"] * speed) / motor["inertia_kg_m2"],
            (current**2 * resistance - motor["cooling_w_per_k"] * rise) / motor["heat_capacity_j_per_k"],
            speed * motor["displacement_l_per_rad"],
            voltage * current,
        )

    def shift(slope, interval):
        return [value + interval * rate for value, rate in zip(state, slope)]

    h = dt / subdivisions
    for _ in range(subdivisions):
        k1 = derivative(state)
        k2 = derivative(shift(k1, h / 2))
        k3 = derivative(shift(k2, h / 2))
        k4 = derivative(shift(k3, h))
        state = shift([a + 2 * b + 2 * c + d for a, b, c, d in zip(k1, k2, k3, k4)], h / 6)
    return state


def plant(request, commands, subdivisions=1024):
    period = request["sample_ms"]
    dt = period / 1000
    tank = request["initial_l"]
    states = [(0.0, 0.0), (0.0, 0.0)]
    steps = []
    for i, (command, scan) in enumerate(zip(commands, request["scans"], strict=True), 1):
        nxt = [
            _advance((*state, 0.0, 0.0), request["motor"], command & bit, dt, subdivisions)
            for bit, state in zip((1, 2), states)
        ]
        speed, rise, litres, energy = zip(*nxt)
        states = list(zip(speed, rise))
        net = fsum([tank, *litres, -dt * scan["draw_l_s"]])
        tank = min(request["capacity_l"], max(0.0, net))
        steps.append({
            "end_ms": i * period, "speed_rad_s": list(speed),
            "winding_c": [v + request["ambient_c"] for v in rise],
            "pumped_l": list(litres), "supply_j": list(energy), "tank_l": tank,
            "unserved_l": max(0.0, -net), "spill_l": max(0.0, net - tank),
        })
    return steps
