"""Single-node transient thermal balance for cabin or equipment-bay studies."""

from __future__ import annotations

import math

STEFAN_BOLTZMANN_W_M2_K4 = 5.670374419e-8
DEFAULT_AIR_CP_J_KG_K = 1005.0


def _positive(value, name, *, allow_zero=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be numeric")
    value = float(value)
    if not math.isfinite(value) or (value < 0 if allow_zero else value <= 0):
        raise ValueError(f"{name} is outside the supported range")
    return value


def _finite_real(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be numeric")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return value


def _solve_midpoint_temperature(current_k, capacity, dt, step, air_cp):
    conductance = step["conductance_W_K"]
    ventilation_conductance = step["ventilation_mass_flow_kg_s"] * air_cp
    radiative_coefficient = (
        step["emissivity"]
        * STEFAN_BOLTZMANN_W_M2_K4
        * step["radiating_area_m2"]
    )
    fixed_heat = step["internal_heat_W"] + step["absorbed_solar_W"]

    def residual(next_k):
        midpoint = 0.5 * (current_k + next_k)
        conduction = conductance * (step["boundary_temperature_K"] - midpoint)
        ventilation = ventilation_conductance * (step["supply_temperature_K"] - midpoint)
        radiation = radiative_coefficient * (
            step["radiative_environment_K"] ** 4 - midpoint**4
        )
        return capacity * (next_k - current_k) / dt - fixed_heat - conduction - ventilation - radiation

    low = 1e-6
    high = max(current_k * 2.0 + 1.0, 1000.0)
    if residual(low) >= 0:
        raise ValueError("thermal equilibrium lies below the supported positive-temperature range")
    while residual(high) <= 0:
        high *= 2.0
        if high > 1e7:
            raise ValueError("thermal balance has no finite positive-temperature solution")
    for _ in range(100):
        midpoint = 0.5 * (low + high)
        if residual(midpoint) <= 0:
            low = midpoint
        else:
            high = midpoint
    return 0.5 * (low + high)


def _validate(request):
    if not isinstance(request, dict):
        raise ValueError("inputs.request must be an object")
    if request.get("scenario") not in ("civil_aircraft_cabin", "spacecraft_equipment_bay"):
        raise ValueError("scenario must identify an aircraft cabin or spacecraft equipment bay")
    capacity = _positive(request.get("thermal_capacity_J_K"), "thermal_capacity_J_K")
    initial = _positive(request.get("initial_temperature_K"), "initial_temperature_K")
    air_cp = _positive(
        request.get("air_heat_capacity_J_kg_K", DEFAULT_AIR_CP_J_KG_K),
        "air_heat_capacity_J_kg_K",
    )
    if not isinstance(request.get("time_steps"), list) or not request["time_steps"]:
        raise ValueError("time_steps must be a non-empty array")

    steps = []
    for index, row in enumerate(request["time_steps"]):
        if not isinstance(row, dict):
            raise ValueError(f"time_steps[{index}] must be an object")
        duration = _positive(row.get("duration_s"), f"time_steps[{index}].duration_s")
        checked = {
            "duration_s": duration,
            "internal_heat_W": _positive(row.get("internal_heat_W", 0.0), f"time_steps[{index}].internal_heat_W", allow_zero=True),
            "absorbed_solar_W": _positive(row.get("absorbed_solar_W", 0.0), f"time_steps[{index}].absorbed_solar_W", allow_zero=True),
            "conductance_W_K": _positive(row.get("conductance_W_K", 0.0), f"time_steps[{index}].conductance_W_K", allow_zero=True),
            "boundary_temperature_K": _positive(row.get("boundary_temperature_K", initial), f"time_steps[{index}].boundary_temperature_K"),
            "ventilation_mass_flow_kg_s": _positive(row.get("ventilation_mass_flow_kg_s", 0.0), f"time_steps[{index}].ventilation_mass_flow_kg_s", allow_zero=True),
            "supply_temperature_K": _positive(row.get("supply_temperature_K", initial), f"time_steps[{index}].supply_temperature_K"),
            "emissivity": _finite_real(row.get("emissivity", 0.0), f"time_steps[{index}].emissivity"),
            "radiating_area_m2": _positive(row.get("radiating_area_m2", 0.0), f"time_steps[{index}].radiating_area_m2", allow_zero=True),
            "radiative_environment_K": _positive(row.get("radiative_environment_K", 3.0), f"time_steps[{index}].radiative_environment_K"),
        }
        if not 0 <= checked["emissivity"] <= 1:
            raise ValueError(f"time_steps[{index}].emissivity must be between 0 and 1")
        steps.append(checked)
    return capacity, initial, air_cp, steps


def run(inputs, parameters):
    if not isinstance(inputs, dict) or set(inputs) != {"request"}:
        raise ValueError("inputs must contain exactly one object named request")
    request = inputs["request"]
    capacity, temperature, air_cp, steps = _validate(request)
    elapsed = 0.0
    history = [{"time_s": 0.0, "temperature_K": temperature}]
    step_results = []

    for index, step in enumerate(steps):
        dt = step["duration_s"]
        next_temperature = _solve_midpoint_temperature(temperature, capacity, dt, step, air_cp)
        midpoint = 0.5 * (temperature + next_temperature)
        conduction_w = step["conductance_W_K"] * (step["boundary_temperature_K"] - midpoint)
        ventilation_w = step["ventilation_mass_flow_kg_s"] * air_cp * (
            step["supply_temperature_K"] - midpoint
        )
        radiation_w = (
            step["emissivity"]
            * STEFAN_BOLTZMANN_W_M2_K4
            * step["radiating_area_m2"]
            * (step["radiative_environment_K"] ** 4 - midpoint**4)
        )
        energy_terms = {
            "internal_heat_J": step["internal_heat_W"] * dt,
            "absorbed_solar_J": step["absorbed_solar_W"] * dt,
            "conduction_J": conduction_w * dt,
            "ventilation_J": ventilation_w * dt,
            "radiation_J": radiation_w * dt,
            "thermal_storage_change_J": capacity * (next_temperature - temperature),
        }
        energy_in_j = sum(energy_terms[key] for key in (
            "internal_heat_J", "absorbed_solar_J", "conduction_J", "ventilation_J", "radiation_J"
        ))
        residual_j = energy_terms["thermal_storage_change_J"] - energy_in_j
        elapsed += dt
        step_results.append({
            "index": index,
            "start_temperature_K": temperature,
            "end_temperature_K": next_temperature,
            "midpoint_temperature_K": midpoint,
            **energy_terms,
            "energy_balance_residual_J": residual_j,
        })
        temperature = next_temperature
        history.append({"time_s": elapsed, "temperature_K": temperature})

    result = {
        "scenario": request["scenario"],
        "elapsed_time_s": elapsed,
        "initial_temperature_K": history[0]["temperature_K"],
        "final_temperature_K": temperature,
        "minimum_temperature_K": min(point["temperature_K"] for point in history),
        "maximum_temperature_K": max(point["temperature_K"] for point in history),
        "temperature_history": history,
        "step_results": step_results,
        "maximum_absolute_energy_residual_J": max(
            abs(step["energy_balance_residual_J"]) for step in step_results
        ),
        "integration_method": "implicit midpoint with scalar monotone bisection",
    }
    return {"result": result}
