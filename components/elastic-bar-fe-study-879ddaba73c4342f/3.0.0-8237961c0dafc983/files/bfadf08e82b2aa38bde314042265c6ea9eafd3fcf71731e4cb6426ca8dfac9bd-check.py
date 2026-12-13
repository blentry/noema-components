"""Independent weak-form and closed-form checks."""
import math
import numpy as np
from scipy.sparse import coo_matrix


def check(outputs: dict, parameters: dict) -> bool:
    try:
        request, result = outputs["request"], outputs["result"]
        length, area, modulus = (
            float(request[key])
            for key in ("length_m", "area_m2", "young_modulus_pa")
        )
        line_load = float(request["distributed_load_n_per_m"])
        count = int(request["elements"])
        positions = np.asarray(result["positions_m"], dtype=float)
        displacement = np.asarray(result["displacement_m"], dtype=float)
        if positions.shape != (count + 1,) or displacement.shape != positions.shape:
            return False
        if not np.all(np.isfinite(displacement)) or displacement[0] != 0:
            return False
        if not np.allclose(
            positions, np.linspace(0, length, count + 1), rtol=0, atol=1e-13
        ):
            return False

        h = length / count
        local = modulus * area / h * np.array([[1.0, -1.0], [-1.0, 1.0]])
        rows, columns, entries = [], [], []
        force = np.zeros(count + 1)
        for element in range(count):
            dofs = (element, element + 1)
            force[list(dofs)] += line_load * h / 2
            for row in range(2):
                for column in range(2):
                    rows.append(dofs[row])
                    columns.append(dofs[column])
                    entries.append(local[row, column])
        matrix = coo_matrix(
            (entries, (rows, columns)), shape=(count + 1, count + 1)
        ).tocsr()
        residual = float(np.max(np.abs((matrix @ displacement - force)[1:])))
        if residual > 1e-7 or not math.isclose(
            residual, result["linear_residual_inf_n"], abs_tol=1e-10
        ):
            return False
        expected_tip = line_load * length**2 / (2 * modulus * area)
        if not math.isclose(result["tip_displacement_m"], expected_tip, rel_tol=1e-9):
            return False
        if not math.isclose(result["reaction_n"], line_load * length, rel_tol=1e-12):
            return False
        for probe in result["probe_results"]:
            x = float(probe["x_m"])
            exact = line_load * (2 * length * x - x**2) / (2 * modulus * area)
            if not math.isclose(probe["reference_m"], exact, rel_tol=1e-12):
                return False
            if not math.isclose(probe["displacement_m"], exact, rel_tol=1e-9, abs_tol=1e-14):
                return False
        return result["element_count"] == count
    except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError):
        return False
