"""Daily FAO-56 reference evapotranspiration, with intermediate terms."""

from __future__ import annotations

import math
from typing import Any

GSC = 0.0820
SIGMA = 4.903e-9


def _number(value: Any, name: str) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(float(value))
    ):
        raise ValueError(f"{name} must be a finite number")
    return float(value)


def _saturation_vapor_pressure(temperature_c: float) -> float:
    return 0.6108 * math.exp(17.27 * temperature_c / (temperature_c + 237.3))


def run(inputs: dict[str, Any], parameters: dict[str, Any]) -> dict[str, Any]:
    del parameters
    if (
        not isinstance(inputs, dict)
        or set(inputs) != {"request"}
        or not isinstance(inputs["request"], dict)
    ):
        raise ValueError("inputs must contain only the request object")
    request = inputs["request"]
    t_min = _number(request.get("tmin_c"), "tmin_c")
    t_max = _number(request.get("tmax_c"), "tmax_c")
    has_humidity_pair = "rhmin_percent" in request and "rhmax_percent" in request
    has_actual_vapor_pressure = "actual_vapor_pressure_kpa" in request
    wind = _number(request.get("wind_speed_2m_m_s"), "wind_speed_2m_m_s")
    elevation = _number(request.get("elevation_m"), "elevation_m")
    latitude = _number(request.get("latitude_deg"), "latitude_deg")
    day = _number(request.get("day_of_year"), "day_of_year")
    year_days = _number(request.get("year_days", 365), "year_days")
    if not (-90 <= t_min <= t_max <= 60) or wind < 0:
        raise ValueError("temperature or wind input is outside its valid range")
    if has_humidity_pair == has_actual_vapor_pressure:
        raise ValueError("provide RHmin/RHmax or actual_vapor_pressure_kpa")
    if has_humidity_pair:
        rh_min = _number(request["rhmin_percent"], "rhmin_percent")
        rh_max = _number(request["rhmax_percent"], "rhmax_percent")
        if not (0 <= rh_min <= rh_max <= 100):
            raise ValueError(
                "relative humidity must satisfy 0 <= RHmin <= RHmax <= 100"
            )
    else:
        actual_vapor_pressure_input = _number(
            request["actual_vapor_pressure_kpa"], "actual_vapor_pressure_kpa"
        )
        if actual_vapor_pressure_input < 0:
            raise ValueError("actual vapor pressure must be non-negative")
    if (
        not (-90 <= latitude <= 90)
        or not (1 <= day <= year_days)
        or year_days not in (365, 366)
    ):
        raise ValueError("latitude or calendar-day input is outside its valid range")
    if not (-500 <= elevation <= 9000):
        raise ValueError("elevation_m must lie between -500 and 9000 m")
    has_radiation = "solar_radiation_mj_m2_day" in request
    has_sunshine = "sunshine_hours" in request
    if has_radiation == has_sunshine:
        raise ValueError(
            "provide exactly one of solar_radiation_mj_m2_day or sunshine_hours"
        )

    phi = math.radians(latitude)
    inverse_distance = 1 + 0.033 * math.cos(2 * math.pi * day / year_days)
    solar_declination = 0.409 * math.sin(2 * math.pi * day / year_days - 1.39)
    sunset_argument = -math.tan(phi) * math.tan(solar_declination)
    sunset_angle = math.acos(min(1.0, max(-1.0, sunset_argument)))
    extraterrestrial_radiation = (
        (24 * 60 / math.pi)
        * GSC
        * inverse_distance
        * (
            sunset_angle * math.sin(phi) * math.sin(solar_declination)
            + math.cos(phi) * math.cos(solar_declination) * math.sin(sunset_angle)
        )
    )
    extraterrestrial_radiation = max(0.0, extraterrestrial_radiation)
    daylight_hours = 24 / math.pi * sunset_angle

    if has_radiation:
        solar_radiation = _number(
            request["solar_radiation_mj_m2_day"], "solar_radiation_mj_m2_day"
        )
        if solar_radiation < 0:
            raise ValueError("solar radiation must be non-negative")
    else:
        sunshine = _number(request["sunshine_hours"], "sunshine_hours")
        if not (0 <= sunshine <= daylight_hours + 1e-10):
            raise ValueError(
                "sunshine_hours must lie between zero and astronomical daylight"
            )
        coefficients = request.get("angstrom_coefficients", [0.25, 0.50])
        if not isinstance(coefficients, list) or len(coefficients) != 2:
            raise ValueError("angstrom_coefficients must contain [a_s, b_s]")
        a_s, b_s = (_number(value, "angstrom coefficient") for value in coefficients)
        solar_radiation = (
            (a_s + b_s * sunshine / daylight_hours) * extraterrestrial_radiation
            if daylight_hours
            else 0.0
        )

    pressure = 101.3 * ((293.0 - 0.0065 * elevation) / 293.0) ** 5.26
    psychrometric_constant = 0.000665 * pressure
    mean_temperature = (t_min + t_max) / 2
    saturation_pressure = (
        _saturation_vapor_pressure(t_min) + _saturation_vapor_pressure(t_max)
    ) / 2
    if has_humidity_pair:
        actual_vapor_pressure = (
            _saturation_vapor_pressure(t_min) * rh_max / 100
            + _saturation_vapor_pressure(t_max) * rh_min / 100
        ) / 2
    else:
        actual_vapor_pressure = actual_vapor_pressure_input
    vapor_pressure_deficit = saturation_pressure - actual_vapor_pressure
    slope = (
        4098
        * _saturation_vapor_pressure(mean_temperature)
        / (mean_temperature + 237.3) ** 2
    )
    clear_sky_radiation = (0.75 + 2e-5 * elevation) * extraterrestrial_radiation
    if clear_sky_radiation > 0:
        cloudiness = min(1.0, max(0.3, solar_radiation / clear_sky_radiation))
    else:
        cloudiness = 0.3
    albedo = 0.23
    net_shortwave_radiation = (1 - albedo) * solar_radiation
    net_longwave_radiation = (
        SIGMA
        * (((t_max + 273.16) ** 4 + (t_min + 273.16) ** 4) / 2)
        * (0.34 - 0.14 * math.sqrt(actual_vapor_pressure))
        * (1.35 * cloudiness - 0.35)
    )
    net_radiation = net_shortwave_radiation - net_longwave_radiation
    soil_heat_flux = _number(
        request.get("soil_heat_flux_mj_m2_day", 0.0), "soil_heat_flux_mj_m2_day"
    )
    eto = (
        0.408 * slope * (net_radiation - soil_heat_flux)
        + psychrometric_constant
        * (900 / (mean_temperature + 273))
        * wind
        * vapor_pressure_deficit
    ) / (slope + psychrometric_constant * (1 + 0.34 * wind))
    result = {
        "eto_mm_day": eto,
        "solar_radiation_mj_m2_day": solar_radiation,
        "extraterrestrial_radiation_mj_m2_day": extraterrestrial_radiation,
        "clear_sky_radiation_mj_m2_day": clear_sky_radiation,
        "net_radiation_mj_m2_day": net_radiation,
        "net_shortwave_radiation_mj_m2_day": net_shortwave_radiation,
        "net_longwave_radiation_mj_m2_day": net_longwave_radiation,
        "soil_heat_flux_mj_m2_day": soil_heat_flux,
        "saturation_vapor_pressure_kpa": saturation_pressure,
        "actual_vapor_pressure_kpa": actual_vapor_pressure,
        "vapor_pressure_deficit_kpa": vapor_pressure_deficit,
        "slope_kpa_per_c": slope,
        "psychrometric_constant_kpa_per_c": psychrometric_constant,
        "daylight_hours": daylight_hours,
    }
    return {"result": result}
