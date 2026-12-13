"""Independent Stallman-equation and depth-profile invariants."""

from __future__ import annotations

import math
from typing import Any


def check(outputs: dict[str, Any], parameters: dict[str, Any]) -> bool:
    try:
        request, result = outputs["request"], outputs["result"]
        tmean = float(request["mean_temperature_c"])
        amplitude = float(request["temperature_amplitude_c"])
        period = float(request["period_s"])
        time = float(request["time_s"])
        rho_c = float(request["bulk_volumetric_heat_capacity_j_m3_k"])
        conductivity = float(request["thermal_conductivity_w_m_k"])
        darcy = float(request["darcy_flux_m_s"])
        cp = float(request["water_heat_capacity_j_kg_k"])
        rho = float(request["water_density_kg_m3"])
        depths = request["depths_m"]
        temperatures = result["temperature_c"]
        if len(depths) != len(temperatures) or len(depths) == 0:
            return False
        if any(float(depth) < 0 for depth in depths):
            return False
        k = math.pi * rho_c / conductivity / period
        v = darcy * cp * rho / (2 * conductivity)
        root = math.sqrt(k * k + v**4 / 4)
        attenuation = math.sqrt(root + v * v / 2) - v
        phase = math.sqrt(max(0.0, root - v * v / 2))
        atol = float(parameters.get("atol", 1e-10))
        rtol = float(parameters.get("rtol", 1e-9))
        for depth, actual in zip(depths, temperatures):
            expected = tmean + amplitude * math.exp(-attenuation * depth) * math.sin(
                2 * math.pi * time / period - phase * depth
            )
            if not math.isfinite(float(actual)) or not math.isclose(
                float(actual), expected, abs_tol=atol, rel_tol=rtol
            ):
                return False
        surface = tmean + amplitude * math.sin(2 * math.pi * time / period)
        return math.isclose(
            result["surface_temperature_c"], surface, abs_tol=atol, rel_tol=rtol
        )
    except (KeyError, TypeError, ValueError, IndexError, OverflowError):
        return False
