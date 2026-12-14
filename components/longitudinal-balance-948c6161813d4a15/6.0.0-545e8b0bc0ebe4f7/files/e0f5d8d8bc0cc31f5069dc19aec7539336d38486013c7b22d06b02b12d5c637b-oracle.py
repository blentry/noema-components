"""Apply the delivered coefficients to a fixed analytical probe without importing the solver."""

import math


def check(outputs, parameters):
    try:
        request = parameters["inputs"]["request"]
        if outputs.get("request", request) != request:
            return False
        expected = parameters["reference"]
        probe = expected["probe"]
        variables = outputs["result"]["variables"]
        inertia = variables["M"]["value"]
        weight = variables["G"]["value"]
        force = math.fsum((inertia * probe["acceleration_mps2"], probe["resistance_N"], weight * probe["projection"]))
        work = force * probe["distance_m"] if force > 0 else 0
        if not (inertia == request["mass_kg"] + request["rotating_mass_kg"] and weight == request["mass_kg"] * 9.80665):
            return False
        observed = {"inertial_mass_kg": inertia, "weight_N": weight, "wheel_force_N": force, "positive_work_J": work}
        return all(
            type(expected[key]) in (int, float) and math.isclose(
                value, expected[key], rel_tol=parameters.get("rtol", 1e-12), abs_tol=parameters.get("atol", 1e-8)
            )
            for key, value in observed.items()
        )
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
