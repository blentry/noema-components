"""Check heat-flow signs, integrated energy closure, and state continuity."""

import math

SIGMA = 5.670374419e-8
DEFAULT_CP = 1005.0


def check(outputs, parameters):
    try:
        request = outputs.get("request", parameters["inputs"]["request"])
        result = outputs["result"]
        if "request" in outputs and request != parameters["inputs"]["request"]:
            return False
        if result["scenario"] != request["scenario"]:
            return False
        capacity = request["thermal_capacity_J_K"]
        air_cp = request.get("air_heat_capacity_J_kg_K", DEFAULT_CP)
        rows = request["time_steps"]
        step_results = result["step_results"]
        history = result["temperature_history"]
        if len(rows) != len(step_results) or len(history) != len(rows) + 1:
            return False
        if not math.isclose(history[0]["temperature_K"], request["initial_temperature_K"], abs_tol=1e-10):
            return False
        if not math.isclose(result["initial_temperature_K"], history[0]["temperature_K"], abs_tol=1e-10):
            return False

        elapsed = 0.0
        residuals = []
        for index, (row, item) in enumerate(zip(rows, step_results)):
            dt = row["duration_s"]
            start = history[index]["temperature_K"]
            end = history[index + 1]["temperature_K"]
            midpoint = 0.5 * (start + end)
            if start <= 0 or end <= 0 or item["index"] != index:
                return False
            if not math.isclose(item["start_temperature_K"], start, rel_tol=1e-11, abs_tol=1e-9):
                return False
            if not math.isclose(item["end_temperature_K"], end, rel_tol=1e-11, abs_tol=1e-9):
                return False
            if not math.isclose(item["midpoint_temperature_K"], midpoint, rel_tol=1e-11, abs_tol=1e-9):
                return False

            conduction = row.get("conductance_W_K", 0.0) * (
                row.get("boundary_temperature_K", start) - midpoint
            ) * dt
            ventilation = row.get("ventilation_mass_flow_kg_s", 0.0) * air_cp * (
                row.get("supply_temperature_K", start) - midpoint
            ) * dt
            radiation = row.get("emissivity", 0.0) * SIGMA * row.get("radiating_area_m2", 0.0) * (
                row.get("radiative_environment_K", 3.0) ** 4 - midpoint**4
            ) * dt
            storage = capacity * (end - start)
            heat_terms = (
                row.get("internal_heat_W", 0.0) * dt,
                row.get("absorbed_solar_W", 0.0) * dt,
                conduction,
                ventilation,
                radiation,
            )
            balance = storage - math.fsum(heat_terms)
            tolerance = 1e-6 * max(1.0, abs(storage), *(abs(term) for term in heat_terms))
            if abs(balance) > tolerance:
                return False
            if not math.isclose(item["energy_balance_residual_J"], balance, rel_tol=1e-6, abs_tol=1e-5):
                return False
            for name, expected_value in (
                ("internal_heat_J", heat_terms[0]),
                ("absorbed_solar_J", heat_terms[1]),
            ):
                if not math.isclose(item[name], expected_value, rel_tol=1e-10, abs_tol=1e-6):
                    return False
            for name, expected_value in zip(
                ("conduction_J", "ventilation_J", "radiation_J", "thermal_storage_change_J"),
                (conduction, ventilation, radiation, storage),
            ):
                if not math.isclose(item[name], expected_value, rel_tol=1e-10, abs_tol=1e-6):
                    return False
            elapsed += dt
            residuals.append(abs(balance))

        if not math.isclose(result["elapsed_time_s"], elapsed, abs_tol=1e-9):
            return False
        if not math.isclose(history[-1]["time_s"], elapsed, abs_tol=1e-9):
            return False
        if not math.isclose(result["final_temperature_K"], history[-1]["temperature_K"], abs_tol=1e-9):
            return False
        if not math.isclose(result["minimum_temperature_K"], min(p["temperature_K"] for p in history), abs_tol=1e-9):
            return False
        if not math.isclose(result["maximum_temperature_K"], max(p["temperature_K"] for p in history), abs_tol=1e-9):
            return False
        if not math.isclose(result["maximum_absolute_energy_residual_J"], max(residuals), rel_tol=1e-5, abs_tol=1e-6):
            return False
        return True
    except (KeyError, TypeError, ValueError, IndexError, OverflowError, ZeroDivisionError):
        return False
