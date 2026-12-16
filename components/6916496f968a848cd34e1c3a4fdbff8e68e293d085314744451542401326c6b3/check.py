"""Check complete hourly BESTEST result series and annual energy integrations."""

import calendar
import csv
import hashlib
import json
import math
from pathlib import Path


CASE_IDS = ("600", "910")
COMPONENT = Path(__file__).resolve().parent
HISTORICAL_CSV = COMPONENT / "resources/OpenStudio-3.11-EnergyPlus-25.2-historical.csv"
HISTORICAL_CSV_SHA256 = "5f6ece651cb0f450bd86466ef0087e755a2843a379808dc2bba6a1989a6e68c2"
RELEASE_RESULTS = {
    "600": (COMPONENT / "resources/GSR-release-v25.2-case600-results.json", "9acdf98120279d5379be28ee11658ac3313a994c03193940c662deb3a23cbbc3"),
    "900": (COMPONENT / "resources/GSR-release-v25.2-case900-results.json", "e3e149331b83638b47f39bb5a19b6fc594ea3bfb6c7001f2e39a769769c30912"),
    "910": (COMPONENT / "resources/GSR-release-v25.2-case910-results.json", "9e1e14d58bd0380c04b51ad7d94f5cf231afa7d2cedaa4546cf477b5c631a4f7"),
}
CASE_LABELS = {
    "600": "600 - Base Case",
    "900": "900 - High-Mass Base Case",
    "910": "910 - High-Mass South Shading",
}


def _official_reference(case_id):
    path, expected_digest = RELEASE_RESULTS[case_id]
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected_digest:
        raise ValueError("pinned BESTEST-GSR release result failed SHA-256 verification")
    metrics = json.loads(path.read_text(encoding="utf-8"))["Envelope Reporting"]
    return {
        "case_label": CASE_LABELS[case_id],
        "energyplus_version": "25.1.0-1c11a3d85f",
        "annual_heating_mwh": float(metrics["annual_heating"]),
        "annual_cooling_mwh": float(metrics["annual_cooling"]),
        "average_zone_temperature_c": float(metrics["avg_temp"]),
        "minimum_zone_temperature_c": float(metrics["min_temp"]),
        "maximum_zone_temperature_c": float(metrics["max_temp"]),
    }


def _historical_total(case_id, load_name):
    with HISTORICAL_CSV.open(newline="", encoding="utf-8-sig") as stream:
        for row in csv.reader(stream):
            if len(row) >= 2 and row[0].strip() == f"Annual {load_name} Loads {case_id}":
                return float(row[1])
    raise ValueError("pinned BESTEST historical result is missing a required case")


def check(outputs, parameters):
    del parameters
    try:
        result = outputs["result"]
        if result["energyplus_version"] != "8.8.0-7c3bbe4830":
            return False
        if result["weather"] != "BESTEST Tucson 725650TYCST":
            return False
        if result["weather_sha256"] != "1d0402144460a26265555a18a9cdfe4f0f7d9b4f57d6194847af7959b518571f":
            return False
        if hashlib.sha256(HISTORICAL_CSV.read_bytes()).hexdigest() != HISTORICAL_CSV_SHA256:
            return False
        if result["historical_comparison_tool_versions"] != "EnergyPlus 25.2.0 / OpenStudio 3.11.0":
            return False
        if result["duration_hours"] != 8760:
            return False
        if result["report_interval"] != "hourly":
            return False
        if result["energy_unit"] != "MWh" or result["temperature_unit"] != "degC":
            return False
        if tuple(item["case_number"] for item in result["scenarios"]) != CASE_IDS:
            return False
        official = result["upstream_gsr_cases"]
        if set(official) != {"600", "900", "910"}:
            return False
        for case_id in ("600", "900", "910"):
            if official[case_id] != _official_reference(case_id):
                return False
        if result["upstream_gsr_release"] != (
            "v25.2 result artifacts, run output reports EnergyPlus 25.1.0-1c11a3d85f"
        ):
            return False

        for scenario in result["scenarios"]:
            case_id = scenario["case_number"]
            if scenario["case_label"] != CASE_LABELS[case_id]:
                return False
            if scenario["upstream_gsr_release_result"] != official[case_id]:
                return False
            historical = scenario["historical_energyplus_25_2_openstudio_3_11_mwh"]
            if not math.isclose(
                historical["heating"], _historical_total(case_id, "Heating"),
                rel_tol=0.0, abs_tol=1e-12,
            ):
                return False
            if not math.isclose(
                historical["cooling"], _historical_total(case_id, "Cooling"),
                rel_tol=0.0, abs_tol=1e-12,
            ):
                return False
            hourly = scenario["hourly"]
            if len(hourly) != 8760:
                return False
            heating_j = 0.0
            cooling_j = 0.0
            temperatures = []
            for expected_index, point in enumerate(hourly, start=1):
                if point["hour_index"] != expected_index:
                    return False
                month, day, hour = point["month"], point["day"], point["hour_ending"]
                if not 1 <= month <= 12:
                    return False
                if not 1 <= day <= calendar.monthrange(2001, month)[1]:
                    return False
                if not 1 <= hour <= 24:
                    return False
                slot = (
                    sum(calendar.monthrange(2001, current)[1] for current in range(1, month))
                    + day - 1
                ) * 24 + hour
                if slot != expected_index:
                    return False
                temperature = float(point["mean_air_temperature_c"])
                heating = float(point["sensible_heating_j"])
                cooling = float(point["sensible_cooling_j"])
                if not all(math.isfinite(value) for value in (temperature, heating, cooling)):
                    return False
                if heating < 0.0 or cooling < 0.0:
                    return False
                temperatures.append(temperature)
                heating_j += heating
                cooling_j += cooling
            if not math.isclose(
                scenario["annual_heating_mwh"], heating_j / 3_600_000_000.0,
                rel_tol=1e-10, abs_tol=1e-10,
            ):
                return False
            if not math.isclose(
                scenario["annual_cooling_mwh"], cooling_j / 3_600_000_000.0,
                rel_tol=1e-10, abs_tol=1e-10,
            ):
                return False
            if not math.isclose(
                scenario["temperature_range_c"]["minimum"], min(temperatures),
                rel_tol=0.0, abs_tol=1e-10,
            ):
                return False
            if not math.isclose(
                scenario["temperature_range_c"]["maximum"], max(temperatures),
                rel_tol=0.0, abs_tol=1e-10,
            ):
                return False
        return True
    except (KeyError, IndexError, TypeError, ValueError, OverflowError, ZeroDivisionError):
        return False
