"""Linear P1 finite-element solve for a uniformly loaded axial elastic bar."""
from __future__ import annotations

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

DEFAULT_REQUEST = {
    "length_m": 2.0,
    "area_m2": 0.01,
    "young_modulus_pa": 200_000_000_000.0,
    "distributed_load_n_per_m": 1000.0,
    "elements": 16,
    "probe_positions_m": [1.0, 2.0],
}


def run(inputs: dict, parameters: dict) -> dict:
    request = {**DEFAULT_REQUEST, **inputs["request"]}
    length, area, modulus = (
        float(request[key])
        for key in ("length_m", "area_m2", "young_modulus_pa")
    )
    line_load = float(request["distributed_load_n_per_m"])
    count = int(request["elements"])
    if min(length, area, modulus, count) <= 0 or count != request["elements"]:
        raise ValueError("length, area, modulus, and integer element count must be positive")

    positions = np.linspace(0.0, length, count + 1)
    element_length = length / count
    local_stiffness = modulus * area / element_length * np.array(
        [[1.0, -1.0], [-1.0, 1.0]]
    )
    rows, columns, entries = [], [], []
    force = np.zeros(count + 1)
    for element in range(count):
        dofs = (element, element + 1)
        force[list(dofs)] += line_load * element_length / 2.0
        for row in range(2):
            for column in range(2):
                rows.append(dofs[row])
                columns.append(dofs[column])
                entries.append(local_stiffness[row, column])

    stiffness = coo_matrix(
        (entries, (rows, columns)), shape=(count + 1, count + 1)
    ).tocsr()
    displacement = np.zeros(count + 1)
    displacement[1:] = spsolve(stiffness[1:, 1:], force[1:])
    probes = []
    for position in request["probe_positions_m"]:
        x = float(position)
        if not 0 <= x <= length:
            raise ValueError("probe positions must lie on the bar")
        element = min(int(x / element_length), count - 1)
        fraction = (x - positions[element]) / element_length
        value = (
            (1 - fraction) * displacement[element]
            + fraction * displacement[element + 1]
        )
        exact = line_load * (2 * length * x - x**2) / (2 * modulus * area)
        probes.append({
            "x_m": x,
            "displacement_m": float(value),
            "reference_m": exact,
            "deviation_m": float(value) - exact,
        })

    residual = stiffness @ displacement - force
    return {"result": {
        "positions_m": positions.tolist(),
        "displacement_m": displacement.tolist(),
        "probe_results": probes,
        "tip_displacement_m": float(displacement[-1]),
        "reaction_n": float(line_load * length),
        "linear_residual_inf_n": float(np.max(np.abs(residual[1:]))),
        "element_count": count,
    }}
