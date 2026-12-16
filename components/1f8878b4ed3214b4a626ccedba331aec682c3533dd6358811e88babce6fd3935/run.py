"""Stallman analytical temperature profile for periodic groundwater heat flow."""

from __future__ import annotations

import math
from typing import Any


def _finite(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be numeric")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite")
    return number


def _profile(request: dict[str, Any]) -> dict[str, Any]:
    mean = _finite(request.get("mean_temperature_c"), "mean_temperature_c")
    amplitude = _finite(
        request.get("temperature_amplitude_c"), "temperature_amplitude_c"
    )
    period = _finite(request.get("period_s"), "period_s")
    time = _finite(request.get("time_s"), "time_s")
    heat_capacity = _finite(
        request.get("bulk_volumetric_heat_capacity_j_m3_k"),
        "bulk_volumetric_heat_capacity_j_m3_k",
    )
    conductivity = _finite(
        request.get("thermal_conductivity_w_m_k"), "thermal_conductivity_w_m_k"
    )
    darcy_flux = _finite(request.get("darcy_flux_m_s"), "darcy_flux_m_s")
    water_heat_capacity = _finite(
        request.get("water_heat_capacity_j_kg_k"), "water_heat_capacity_j_kg_k"
    )
    water_density = _finite(request.get("water_density_kg_m3"), "water_density_kg_m3")
    depths = request.get("depths_m")
    if not isinstance(depths, list) or not depths:
        raise ValueError("depths_m must be a non-empty list")
    depths = [
        _finite(value, f"depths_m[{index}]") for index, value in enumerate(depths)
    ]
    if min(depths) < 0:
        raise ValueError("depth is positive downward from the surface")
    if (
        period <= 0
        or heat_capacity <= 0
        or conductivity <= 0
        or water_heat_capacity <= 0
        or water_density <= 0
    ):
        raise ValueError("period and thermal material properties must be positive")

    kappa = math.pi * heat_capacity / conductivity / period
    advective = darcy_flux * water_heat_capacity * water_density / (2 * conductivity)
    root = math.sqrt(kappa * kappa + advective**4 / 4)
    attenuation = math.sqrt(root + advective**2 / 2) - advective
    phase = math.sqrt(max(0.0, root - advective**2 / 2))
    temperatures = [
        mean
        + amplitude
        * math.exp(-attenuation * depth)
        * math.sin(2 * math.pi * time / period - phase * depth)
        for depth in depths
    ]
    return {
        "time_s": time,
        "period_s": period,
        "depth_m": depths,
        "temperature_c": temperatures,
        "attenuation_per_m": attenuation,
        "phase_shift_per_m": phase,
        "surface_temperature_c": mean
        + amplitude * math.sin(2 * math.pi * time / period),
    }


def run(inputs: dict[str, Any], parameters: dict[str, Any]) -> dict[str, Any]:
    del parameters
    if not isinstance(inputs, dict) or set(inputs) != {"request"}:
        raise ValueError("inputs must contain only request")
    if not isinstance(inputs["request"], dict):
        raise TypeError("request must be an object")
    return {"result": _profile(inputs["request"])}
