"""Check FAO-56 meteorological and energy-equation invariants."""

from __future__ import annotations

import math
from typing import Any


def _es(temperature_c: float) -> float:
    return 0.6108 * math.exp(17.27 * temperature_c / (temperature_c + 237.3))


def check(outputs: dict[str, Any], parameters: dict[str, Any]) -> bool:
    try:
        request, result = outputs["request"], outputs["result"]
        tmin, tmax = float(request["tmin_c"]), float(request["tmax_c"])
        tmean = (tmin + tmax) / 2
        es = (_es(tmin) + _es(tmax)) / 2
        if "actual_vapor_pressure_kpa" in request:
            ea = float(request["actual_vapor_pressure_kpa"])
        else:
            ea = (
                _es(tmin) * float(request["rhmax_percent"])
                + _es(tmax) * float(request["rhmin_percent"])
            ) / 200
        atol = float(parameters.get("atol", 1e-8))
        rtol = float(parameters.get("rtol", 1e-7))
        numeric = [float(value) for value in result.values()]
        if not all(math.isfinite(value) for value in numeric):
            return False
        if float(result["actual_vapor_pressure_kpa"]) < 0:
            return False
        if not math.isclose(
            float(result["saturation_vapor_pressure_kpa"]),
            es,
            abs_tol=atol,
            rel_tol=rtol,
        ):
            return False
        if not math.isclose(
            float(result["actual_vapor_pressure_kpa"]), ea, abs_tol=atol, rel_tol=rtol
        ):
            return False
        vpd = es - ea
        if not math.isclose(
            float(result["vapor_pressure_deficit_kpa"]), vpd, abs_tol=atol, rel_tol=rtol
        ):
            return False
        rn = float(result["net_shortwave_radiation_mj_m2_day"]) - float(
            result["net_longwave_radiation_mj_m2_day"]
        )
        if not math.isclose(
            float(result["net_radiation_mj_m2_day"]), rn, abs_tol=atol, rel_tol=rtol
        ):
            return False
        delta = float(result["slope_kpa_per_c"])
        gamma = float(result["psychrometric_constant_kpa_per_c"])
        wind = float(request["wind_speed_2m_m_s"])
        soil = float(request.get("soil_heat_flux_mj_m2_day", 0.0))
        independently_recomputed = (
            0.408 * delta * (rn - soil) + gamma * (900 / (tmean + 273)) * wind * vpd
        ) / (delta + gamma * (1 + 0.34 * wind))
        return math.isclose(
            float(result["eto_mm_day"]),
            independently_recomputed,
            abs_tol=atol,
            rel_tol=rtol,
        )
    except (KeyError, TypeError, ValueError, IndexError, OverflowError):
        return False
