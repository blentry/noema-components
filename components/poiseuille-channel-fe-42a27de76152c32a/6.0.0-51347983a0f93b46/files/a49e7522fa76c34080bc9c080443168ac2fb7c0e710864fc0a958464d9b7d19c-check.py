"""Independent weak-form and analytical checks for plane Poiseuille flow."""
import math
import numpy as np
from scipy.sparse import coo_matrix


def check(outputs: dict, parameters: dict) -> bool:
    try:
        request, result = outputs["request"], outputs["result"]
        half_gap = float(request["half_gap_m"])
        viscosity = float(request["dynamic_viscosity_pa_s"])
        gradient = float(request["pressure_gradient_pa_per_m"])
        count = int(request["elements"])
        positions = np.asarray(result["y_m"], dtype=float)
        velocity = np.asarray(result["velocity_m_per_s"], dtype=float)
        if positions.shape != (count+1,) or velocity.shape != positions.shape:
            return False
        if not np.allclose(positions, np.linspace(-half_gap, half_gap, count+1), rtol=0, atol=1e-14):
            return False
        if velocity[0] != 0 or velocity[-1] != 0 or not np.all(np.isfinite(velocity)):
            return False

        h = 2*half_gap/count
        local = viscosity/h*np.array([[1.0,-1.0],[-1.0,1.0]])
        rows, columns, entries = [], [], []
        force = np.zeros(count+1)
        for element in range(count):
            dofs = (element, element+1)
            force[list(dofs)] += gradient*h/2
            for row in range(2):
                for column in range(2):
                    rows.append(dofs[row]); columns.append(dofs[column]); entries.append(local[row,column])
        matrix=coo_matrix((entries,(rows,columns)),shape=(count+1,count+1)).tocsr()
        residual=float(np.max(np.abs((matrix@velocity-force)[1:-1])))
        if residual > 1e-9 or not math.isclose(residual,result["linear_residual_inf_pa"],abs_tol=1e-12):
            return False

        profile=gradient*(half_gap**2-positions**2)/(2*viscosity)
        center_reference=gradient*half_gap**2/(2*viscosity)
        flow_reference=2*gradient*half_gap**3/(3*viscosity)
        center=float(np.interp(0.0,positions,velocity))
        flow=float(np.trapezoid(velocity,positions))
        if np.max(np.abs(velocity - profile)) > 1e-10:
            return False
        return (
            math.isclose(center,result["center_velocity_m_per_s"],rel_tol=1e-12)
            and math.isclose(flow,result["flow_per_span_m2_per_s"],rel_tol=1e-12)
            and math.isclose(center_reference,result["center_velocity_reference_m_per_s"],rel_tol=1e-12)
            and math.isclose(flow_reference,result["flow_per_span_reference_m2_per_s"],rel_tol=1e-12)
            and result["element_count"]==count
        )
    except (KeyError,TypeError,ValueError,IndexError,ZeroDivisionError):
        return False
