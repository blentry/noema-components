"""Independent closed-form reference check for uniform one-section cases."""

import math

GRAVITY_MPS2 = 9.80665


def _close(actual, expected, atol, rtol):
    return abs(actual - expected) <= atol + rtol * abs(expected)


def _uniform_reference(request):
    if request.get("initial_speed_mps", 0) != 0 or request.get("terminal_speed_mps", 0) != 0:
        return None
    route = request.get("route")
    if not isinstance(route, list) or len(route) != 1:
        return None
    train = request.get("train", {})
    resistance = train.get("davis_resistance_N", {})
    if resistance.get("B") != 0 or resistance.get("C") != 0:
        return None

    mass = train["mass_kg"]
    inertia = mass + train.get("rotating_mass_kg", 0)
    grade_load = mass * GRAVITY_MPS2 * route[0]["grade"]
    constant_resistance = resistance["A"] + grade_load
    acceleration = (train["max_tractive_effort_N"] - constant_resistance) / inertia
    braking_deceleration = (train["max_brake_force_N"] + constant_resistance) / inertia
    length = route[0]["length_m"]
    if acceleration <= 0 or braking_deceleration <= 0:
        return None

    unconstrained_peak = math.sqrt(
        2.0 * length * acceleration * braking_deceleration
        / (acceleration + braking_deceleration)
    )
    peak = min(unconstrained_peak, route[0]["speed_limit_mps"])
    accelerate_distance = peak * peak / (2.0 * acceleration)
    brake_distance = peak * peak / (2.0 * braking_deceleration)
    cruise_distance = length - accelerate_distance - brake_distance
    if cruise_distance < -1e-8:
        return None
    cruise_distance = max(0.0, cruise_distance)
    running_time = peak / acceleration + peak / braking_deceleration
    if cruise_distance:
        running_time += cruise_distance / peak
    wheel_work_j = (
        train["max_tractive_effort_N"] * accelerate_distance
        + max(0.0, constant_resistance) * cruise_distance
    )
    return {
        "distance_m": length,
        "running_time_s": running_time,
        "peak_speed_mps": peak,
        "wheel_traction_energy_Wh": wheel_work_j / 3600.0,
    }


def check(outputs, parameters):
    """Compare results to independent kinematics, force balance, and case data."""
    try:
        request = parameters["inputs"]["request"]
        reference = parameters["reference"]
        result = outputs["result"]
        if "request" in outputs and outputs["request"] != request:
            return False
        analytic = _uniform_reference(request)
        if analytic is None:
            return False
        atol = float(parameters.get("atol", 1e-5))
        rtol = float(parameters.get("rtol", 1e-7))
        for field, calculated in analytic.items():
            if field not in reference or field not in result:
                return False
            if not _close(float(reference[field]), calculated, atol, rtol):
                return False
            if not _close(float(result[field]), calculated, atol, rtol):
                return False
        return True
    except (KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError):
        return False
