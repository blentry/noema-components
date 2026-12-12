"""Independent Newton solver for single-node implicit-midpoint heat balance."""

import math

SIGMA = 5.670374419e-8
DEFAULT_CP = 1005.0


def _newton_temperature(start, capacity, dt, row, air_cp):
    ventilation = row.get("ventilation_mass_flow_kg_s", 0.0) * air_cp
    radiation = row.get("emissivity", 0.0) * SIGMA * row.get("radiating_area_m2", 0.0)
    fixed = row.get("internal_heat_W", 0.0) + row.get("absorbed_solar_W", 0.0)
    conductance = row.get("conductance_W_K", 0.0)
    boundary = row.get("boundary_temperature_K", start)
    supply = row.get("supply_temperature_K", start)
    radiative_environment = row.get("radiative_environment_K", 3.0)

    def balance(temperature):
        midpoint = (start + temperature) * 0.5
        flux = fixed + conductance * (boundary - midpoint)
        flux += ventilation * (supply - midpoint)
        flux += radiation * (radiative_environment**4 - midpoint**4)
        return capacity * (temperature - start) / dt - flux

    temperature = start + dt * fixed / capacity
    for _ in range(80):
        midpoint = (start + temperature) * 0.5
        derivative = capacity / dt + 0.5 * conductance + 0.5 * ventilation
        derivative += 2.0 * radiation * midpoint**3
        correction = balance(temperature) / derivative
        temperature -= correction
        if temperature <= 0 or not math.isfinite(temperature):
            return None
        if abs(correction) <= 2e-12 * max(1.0, abs(temperature)):
            return temperature
    return None


def _reference(request):
    capacity = request["thermal_capacity_J_K"]
    temperature = request["initial_temperature_K"]
    air_cp = request.get("air_heat_capacity_J_kg_K", DEFAULT_CP)
    history = [temperature]
    elapsed = 0.0
    residual_max = 0.0
    for row in request["time_steps"]:
        duration = row["duration_s"]
        next_temperature = _newton_temperature(temperature, capacity, duration, row, air_cp)
        if next_temperature is None:
            raise ValueError("independent Newton reference failed to converge")
        midpoint = 0.5 * (temperature + next_temperature)
        fixed = row.get("internal_heat_W", 0.0) + row.get("absorbed_solar_W", 0.0)
        input_power = fixed
        input_power += row.get("conductance_W_K", 0.0) * (
            row.get("boundary_temperature_K", temperature) - midpoint
        )
        input_power += row.get("ventilation_mass_flow_kg_s", 0.0) * air_cp * (
            row.get("supply_temperature_K", temperature) - midpoint
        )
        input_power += row.get("emissivity", 0.0) * SIGMA * row.get("radiating_area_m2", 0.0) * (
            row.get("radiative_environment_K", 3.0) ** 4 - midpoint**4
        )
        residual = capacity * (next_temperature - temperature) - input_power * duration
        residual_max = max(residual_max, abs(residual))
        elapsed += duration
        temperature = next_temperature
        history.append(temperature)
    return {
        "scenario": request["scenario"],
        "elapsed_time_s": elapsed,
        "final_temperature_K": temperature,
        "temperature_history_K": history,
        "maximum_absolute_energy_residual_J": residual_max,
    }


def check(outputs, parameters):
    try:
        request = parameters["inputs"]["request"]
        expected = parameters["reference"]
        result = outputs["result"]
        if "request" in outputs and outputs["request"] != request:
            return False
        independently_solved = _reference(request)
        atol = float(parameters.get("atol", 1e-6))
        rtol = float(parameters.get("rtol", 1e-9))
        for key, value in independently_solved.items():
            if key not in expected:
                return False
            other = expected[key]
            if isinstance(value, str):
                if value != other or value != result.get(key):
                    return False
            elif isinstance(value, list):
                actual_history = [point["temperature_K"] for point in result["temperature_history"]]
                if len(value) != len(other) or len(value) != len(actual_history):
                    return False
                for left, right, actual in zip(value, other, actual_history):
                    if abs(float(left) - actual) > atol + rtol * abs(actual):
                        return False
                    if abs(float(left) - float(right)) > atol + rtol * abs(actual):
                        return False
            else:
                if abs(float(other) - value) > atol + rtol * abs(value):
                    return False
                if abs(float(result[key]) - value) > atol + rtol * abs(value):
                    return False
        return True
    except (KeyError, TypeError, ValueError, OverflowError, ZeroDivisionError):
        return False
