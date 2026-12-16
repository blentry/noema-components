"""Transient one-dimensional conduction model for NAFEMS T3."""

from __future__ import annotations

import math
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve


def solve(request: dict) -> dict:
    length = float(request["length_m"])
    area = float(request["area_m2"])
    conductivity = float(request["conductivity_w_per_m_k"])
    density = float(request["density_kg_per_m3"])
    specific_heat = float(request["specific_heat_j_per_kg_k"])
    boundary_amplitude = float(request["boundary_amplitude_c"])
    period = float(request["boundary_period_s"])
    step_size = float(request["time_step_s"])
    stop_time = float(request["stop_time_s"])
    elements = int(request["elements"])
    probe_x = float(request["probe_x_m"])
    probe_time = float(request["probe_time_s"])
    theta = float(request["theta"])
    if min(length, area, conductivity, density, specific_heat, period, step_size, stop_time, elements) <= 0:
        raise ValueError("positive geometry, material, time, and mesh values are required")
    if elements != request["elements"] or not 0 <= probe_x <= length:
        raise ValueError("element count must be integer and probe must lie in the bar")
    if not 0.0 <= theta <= 1.0:
        raise ValueError("theta must lie in [0, 1]")
    steps = round(stop_time / step_size)
    probe_step = round(probe_time / step_size)
    if not math.isclose(steps * step_size, stop_time, abs_tol=1e-12):
        raise ValueError("stop time must be an integer number of time steps")
    if not math.isclose(probe_step * step_size, probe_time, abs_tol=1e-12):
        raise ValueError("probe time must be an integer number of time steps")

    node_count = elements + 1
    h = length / elements
    local_mass = density * specific_heat * area * h / 6.0 * np.array([[2.0, 1.0], [1.0, 2.0]])
    local_stiffness = conductivity * area / h * np.array([[1.0, -1.0], [-1.0, 1.0]])
    rows, columns, mass_values, stiffness_values = [], [], [], []
    for element in range(elements):
        dofs = (element, element + 1)
        for i in range(2):
            for j in range(2):
                rows.append(dofs[i])
                columns.append(dofs[j])
                mass_values.append(local_mass[i, j])
                stiffness_values.append(local_stiffness[i, j])
    shape = (node_count, node_count)
    mass = coo_matrix((mass_values, (rows, columns)), shape=shape).tocsr()
    stiffness = coo_matrix((stiffness_values, (rows, columns)), shape=shape).tocsr()
    free = np.arange(1, elements)
    old_operator = mass[free][:, free] / step_size - (1.0 - theta) * stiffness[free][:, free]
    new_operator = mass[free][:, free] / step_size + theta * stiffness[free][:, free]
    old_boundary = mass[free][:, [0, elements]] / step_size - (1.0 - theta) * stiffness[free][:, [0, elements]]
    new_boundary = mass[free][:, [0, elements]] / step_size + theta * stiffness[free][:, [0, elements]]

    times = np.arange(steps + 1) * step_size
    boundary = boundary_amplitude * np.sin(math.pi * times / period)
    temperature = np.zeros((steps + 1, node_count))
    temperature[:, 0] = boundary
    temperature[:, -1] = boundary
    for step in range(steps):
        old_edges = np.array([temperature[step, 0], temperature[step, -1]])
        new_edges = np.array([boundary[step + 1], boundary[step + 1]])
        rhs = (
            old_operator @ temperature[step, free]
            + old_boundary @ old_edges
            - new_boundary @ new_edges
        )
        temperature[step + 1, free] = spsolve(new_operator, rhs)

    positions = np.linspace(0.0, length, node_count)
    probe_temperature = float(np.interp(probe_x, positions, temperature[probe_step]))
    residuals = []
    for step in range(steps):
        old_vector = temperature[step]
        new_vector = temperature[step + 1]
        residual = (
            mass @ (new_vector - old_vector) / step_size
            + stiffness @ (theta * new_vector + (1.0 - theta) * old_vector)
        )
        residuals.append(float(np.max(np.abs(residual[free]))))
    return {
        "node_x_m": positions.tolist(),
        "temperature_history_c": temperature.tolist(),
        "temperature_at_probe_time_c": temperature[probe_step].tolist(),
        "probe_temperature_c": probe_temperature,
        "probe_reference_c": 36.6,
        "probe_deviation_from_reference_c": probe_temperature - 36.6,
        "max_discrete_energy_residual_w": max(residuals, default=0.0),
        "time_step_count": steps,
        "probe_time_s": probe_time,
        "time_step_s": step_size,
    }
