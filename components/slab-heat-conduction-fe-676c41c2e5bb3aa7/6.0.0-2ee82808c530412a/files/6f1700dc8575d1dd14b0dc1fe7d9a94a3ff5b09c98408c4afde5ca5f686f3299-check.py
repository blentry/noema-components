"""Independent matrix, boundary, and point-output checks for NAFEMS T3."""

import math

import numpy as np
from scipy.sparse import coo_matrix


def check(outputs: dict, parameters: dict) -> bool:
    try:
        request, result = outputs["request"], outputs["result"]
        if result["benchmark"] != "NAFEMS T3 transient bar heat conduction":
            return False
        if result["request"] != request:
            return False
        length = float(request["length_m"])
        area = float(request["area_m2"])
        conductivity = float(request["conductivity_w_per_m_k"])
        density = float(request["density_kg_per_m3"])
        specific_heat = float(request["specific_heat_j_per_kg_k"])
        amplitude = float(request["boundary_amplitude_c"])
        period = float(request["boundary_period_s"])
        dt = float(request["time_step_s"])
        stop = float(request["stop_time_s"])
        count = int(request["elements"])
        theta = float(request["theta"])
        if min(length, area, conductivity, density, specific_heat, period, dt, count) <= 0:
            return False
        if not 0 <= theta <= 1 or count != request["elements"]:
            return False
        step_count = round(stop / dt)
        probe_step = round(float(request["probe_time_s"]) / dt)
        if (
            not math.isclose(step_count * dt, stop, abs_tol=1e-12)
            or not math.isclose(probe_step * dt, request["probe_time_s"], abs_tol=1e-12)
            or not 0 <= probe_step <= step_count
        ):
            return False

        positions = np.asarray(result["node_x_m"], dtype=float)
        history = np.asarray(result["temperature_history_c"], dtype=float)
        probe_field = np.asarray(result["temperature_at_probe_time_c"], dtype=float)
        expected_positions = np.linspace(0.0, length, count + 1)
        if positions.shape != (count + 1,) or not np.allclose(
            positions, expected_positions, rtol=0, atol=1e-14
        ):
            return False
        if history.shape != (step_count + 1, count + 1) or not np.all(np.isfinite(history)):
            return False
        if not np.allclose(probe_field, history[probe_step], rtol=0, atol=1e-12):
            return False

        times = np.arange(step_count + 1) * dt
        prescribed = amplitude * np.sin(math.pi * times / period)
        if not np.allclose(history[:, 0], prescribed, rtol=0, atol=1e-11):
            return False
        if not np.allclose(history[:, -1], prescribed, rtol=0, atol=1e-11):
            return False

        h = length / count
        local_mass = density * specific_heat * area * h / 6 * np.array(
            [[2.0, 1.0], [1.0, 2.0]]
        )
        local_stiffness = conductivity * area / h * np.array(
            [[1.0, -1.0], [-1.0, 1.0]]
        )
        rows, columns, mass_values, stiffness_values = [], [], [], []
        for element in range(count):
            dofs = (element, element + 1)
            for row in range(2):
                for column in range(2):
                    rows.append(dofs[row])
                    columns.append(dofs[column])
                    mass_values.append(local_mass[row, column])
                    stiffness_values.append(local_stiffness[row, column])
        shape = (count + 1, count + 1)
        mass = coo_matrix((mass_values, (rows, columns)), shape=shape).tocsr()
        stiffness = coo_matrix((stiffness_values, (rows, columns)), shape=shape).tocsr()
        free = np.arange(1, count)
        residual_norm = 0.0
        for step in range(step_count):
            previous = history[step]
            current = history[step + 1]
            residual = (
                mass @ (current - previous) / dt
                + stiffness @ (theta * current + (1.0 - theta) * previous)
            )
            residual_norm = max(residual_norm, float(np.max(np.abs(residual[free]))))
        if not math.isclose(
            residual_norm,
            result["max_discrete_energy_residual_w"],
            rel_tol=1e-7,
            abs_tol=1e-10,
        ):
            return False
        if residual_norm > 1e-7:
            return False

        probe = float(np.interp(float(request["probe_x_m"]), positions, history[probe_step]))
        if not math.isclose(probe, result["probe_temperature_c"], rel_tol=1e-12, abs_tol=1e-12):
            return False
        if result["probe_reference_c"] != 36.6:
            return False
        if not math.isclose(
            result["probe_deviation_from_reference_c"],
            probe - 36.6,
            rel_tol=1e-12,
            abs_tol=1e-12,
        ):
            return False
        if result["time_step_count"] != step_count:
            return False
        return len(result["resource_sha256"]) == 64 and len(result["material_sha256"]) == 64
    except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError):
        return False
