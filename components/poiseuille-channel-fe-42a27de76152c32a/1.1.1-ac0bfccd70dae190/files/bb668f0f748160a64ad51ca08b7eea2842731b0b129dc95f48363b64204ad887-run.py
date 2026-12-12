"""P1 finite-element solution of fully developed plane channel flow."""
from __future__ import annotations
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

DEFAULT_REQUEST = {
    "half_gap_m": 0.005,
    "dynamic_viscosity_pa_s": 0.001,
    "pressure_gradient_pa_per_m": 100.0,
    "elements": 32,
}


def run(inputs: dict, parameters: dict) -> dict:
    request = {**DEFAULT_REQUEST, **inputs["request"]}
    half_gap, viscosity, gradient = (
        float(request[key])
        for key in (
            "half_gap_m",
            "dynamic_viscosity_pa_s",
            "pressure_gradient_pa_per_m",
        )
    )
    count = int(request["elements"])
    if min(half_gap, viscosity, count) <= 0 or count != request["elements"]:
        raise ValueError("half-gap, viscosity, and integer element count must be positive")

    positions = np.linspace(-half_gap, half_gap, count + 1)
    h = 2 * half_gap / count
    local = viscosity / h * np.array([[1.0, -1.0], [-1.0, 1.0]])
    rows, columns, entries = [], [], []
    force = np.zeros(count + 1)
    for element in range(count):
        dofs = (element, element + 1)
        force[list(dofs)] += gradient * h / 2
        for row in range(2):
            for column in range(2):
                rows.append(dofs[row])
                columns.append(dofs[column])
                entries.append(local[row, column])
    matrix = coo_matrix(
        (entries, (rows, columns)), shape=(count + 1, count + 1)
    ).tocsr()
    velocity = np.zeros(count + 1)
    velocity[1:-1] = spsolve(matrix[1:-1, 1:-1], force[1:-1])

    center_reference = gradient * half_gap**2 / (2 * viscosity)
    flow_reference = 2 * gradient * half_gap**3 / (3 * viscosity)
    center = float(np.interp(0.0, positions, velocity))
    flow = float(np.trapezoid(velocity, positions))
    residual = matrix @ velocity - force
    return {"result": {
        "y_m": positions.tolist(),
        "velocity_m_per_s": velocity.tolist(),
        "center_velocity_m_per_s": center,
        "center_velocity_reference_m_per_s": center_reference,
        "center_velocity_relative_error": abs(center-center_reference)/center_reference,
        "flow_per_span_m2_per_s": flow,
        "flow_per_span_reference_m2_per_s": flow_reference,
        "flow_relative_error": abs(flow-flow_reference)/flow_reference,
        "linear_residual_inf_pa": float(np.max(np.abs(residual[1:-1]))),
        "element_count": count,
    }}
