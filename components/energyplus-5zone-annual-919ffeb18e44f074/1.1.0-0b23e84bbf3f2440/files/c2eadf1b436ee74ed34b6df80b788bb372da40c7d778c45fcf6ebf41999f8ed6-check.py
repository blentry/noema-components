"""Check annual EnergyPlus output structure and independent energy accounting."""

import calendar
import math


ZONES = {"SPACE1-1", "SPACE2-1", "SPACE3-1", "SPACE4-1", "SPACE5-1"}


def check(outputs, parameters):
    del parameters
    try:
        request = outputs["request"]
        result = outputs["result"]
        series = result["series"]
        if request.get("run_period", "annual") != "annual":
            return False
        if result["model"] != "EnergyPlus 5ZoneAirCooled":
            return False
        if not result["energyplus_version"].startswith("26.2.0-4bd7a1f26f"):
            return False
        if result["weather"] != "Chicago O'Hare TMY3":
            return False
        if result["run_period"] != "annual" or result["report_interval"] != "hourly":
            return False
        if len(series) != 8760:
            return False
        if result["units"] != {
            "temperature": "degC",
            "sensible_rate": "W",
            "electricity": "kWh per hour",
            "annual_energy": "kWh",
        }:
            return False

        zone_temperatures = {zone: [] for zone in ZONES}
        heating_sum_wh = 0.0
        cooling_sum_wh = 0.0
        electricity_sum_kwh = 0.0
        previous_slot = 0

        for expected_index, row in enumerate(series, start=1):
            if row["hour_index"] != expected_index:
                return False
            month = row["month"]
            day = row["day"]
            hour = row["hour_ending"]
            if not 1 <= month <= 12 or not 1 <= day <= calendar.monthrange(2001, month)[1]:
                return False
            if not 1 <= hour <= 24:
                return False
            slot = (sum(calendar.monthrange(2001, value)[1] for value in range(1, month)) + day - 1) * 24 + hour
            if slot != expected_index or slot <= previous_slot:
                return False
            previous_slot = slot

            outdoor = float(row["outdoor_temperature_c"])
            electricity = float(row["facility_electricity_kwh"])
            if not math.isfinite(outdoor) or not -90.0 <= outdoor <= 65.0:
                return False
            if not math.isfinite(electricity) or electricity < 0.0:
                return False
            electricity_sum_kwh += electricity

            temperatures = row["zone_mean_air_temperature_c"]
            heating = row["zone_sensible_heating_w"]
            cooling = row["zone_sensible_cooling_w"]
            if set(temperatures) != ZONES or set(heating) != ZONES or set(cooling) != ZONES:
                return False
            for zone in ZONES:
                temperature = float(temperatures[zone])
                heating_w = float(heating[zone])
                cooling_w = float(cooling[zone])
                if not math.isfinite(temperature) or not -50.0 <= temperature <= 80.0:
                    return False
                if not math.isfinite(heating_w) or heating_w < -1e-6:
                    return False
                if not math.isfinite(cooling_w) or cooling_w < -1e-6:
                    return False
                zone_temperatures[zone].append(temperature)
                heating_sum_wh += max(0.0, heating_w)
                cooling_sum_wh += max(0.0, cooling_w)

        annual = result["annual_energy_kwh"]
        expected_energy = {
            "facility_electricity": electricity_sum_kwh,
            "five_zone_sensible_heating": heating_sum_wh / 1000.0,
            "five_zone_sensible_cooling": cooling_sum_wh / 1000.0,
        }
        if set(annual) != set(expected_energy):
            return False
        for key, expected in expected_energy.items():
            if not math.isfinite(float(annual[key])):
                return False
            if not math.isclose(annual[key], expected, rel_tol=1e-10, abs_tol=1e-8):
                return False

        ranges = result["zone_temperature_range_c"]
        if set(ranges) != ZONES:
            return False
        for zone, values in zone_temperatures.items():
            if not math.isclose(ranges[zone]["minimum_c"], min(values), abs_tol=1e-10):
                return False
            if not math.isclose(ranges[zone]["maximum_c"], max(values), abs_tol=1e-10):
                return False
        return True
    except (KeyError, TypeError, ValueError, OverflowError, ZeroDivisionError):
        return False
