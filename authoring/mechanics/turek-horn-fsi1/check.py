"""Check units, mesh, and finite physical outputs for the FSI1 solve."""

import math


def check(outputs: dict, parameters: dict) -> bool:
    try:
        request = outputs["request"]
        result = outputs["result"]
        values = (
            result["drag_N_per_m"],
            result["lift_N_per_m"],
            result["tip_x_mm"],
            result["tip_y_mm"],
        )
        if not all(math.isfinite(float(value)) for value in values):
            return False
        if (
            float(result["drag_N_per_m"]) <= 0
            or float(result["lift_N_per_m"]) <= 0
            or float(result["tip_y_mm"]) <= 0
        ):
            return False
        if result["benchmark"] != "Turek-Hron FSI1 steady":
            return False
        if request.get("mesh_size_mm", result["mesh_size_mm"]) != result["mesh_size_mm"]:
            return False
        if request.get("coarsening", result["coarsening"]) != result["coarsening"]:
            return False
        if result["fluid_elements"] <= 0 or result["solid_elements"] <= 0:
            return False
        if len(result["material_sha256"]) != 64:
            return False
        if result["solver"] != "Nutils 9.1 Turek–Hron example":
            return False
        if not result["gmsh_version"]:
            return False
        return True
    except (KeyError, TypeError, ValueError):
        return False
