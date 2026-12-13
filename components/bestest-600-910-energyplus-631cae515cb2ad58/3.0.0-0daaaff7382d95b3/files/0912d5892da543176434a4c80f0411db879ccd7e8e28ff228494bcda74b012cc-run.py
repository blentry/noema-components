"""Run pinned BESTEST 600/910 models with one shared Tucson weather file."""

import csv
import hashlib
import json
import math
import re
import subprocess
import tempfile
from pathlib import Path


COMPONENT = Path(__file__).resolve().parent
RESOURCES = COMPONENT / "resources"
CASES = {
    "600": RESOURCES / "BESTEST-600.idf",
    "910": RESOURCES / "BESTEST-910.idf",
}
WEATHER = RESOURCES / "725650TYCST.epw"
HISTORICAL_CSV = RESOURCES / "OpenStudio-3.11-EnergyPlus-25.2-historical.csv"
EXPECTED_VERSION = "EnergyPlus, Version 8.8.0-7c3bbe4830"
HISTORICAL_CSV_SHA256 = "5f6ece651cb0f450bd86466ef0087e755a2843a379808dc2bba6a1989a6e68c2"
RELEASE_RESULTS = {
    "600": (RESOURCES / "GSR-release-v25.2-case600-results.json", "9acdf98120279d5379be28ee11658ac3313a994c03193940c662deb3a23cbbc3"),
    "900": (RESOURCES / "GSR-release-v25.2-case900-results.json", "e3e149331b83638b47f39bb5a19b6fc594ea3bfb6c7001f2e39a769769c30912"),
    "910": (RESOURCES / "GSR-release-v25.2-case910-results.json", "9e1e14d58bd0380c04b51ad7d94f5cf231afa7d2cedaa4546cf477b5c631a4f7"),
}
CASE_LABELS = {
    "600": "600 - Base Case",
    "900": "900 - High-Mass Base Case",
    "910": "910 - High-Mass South Shading",
}


def _official_release_reference(case_id):
    path, expected_digest = RELEASE_RESULTS[case_id]
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected_digest:
        raise RuntimeError(f"pinned BESTEST-GSR release result for case {case_id} failed SHA-256 verification")
    document = json.loads(path.read_text(encoding="utf-8"))
    metrics = document["Envelope Reporting"]
    return {
        "case_label": CASE_LABELS[case_id],
        "energyplus_version": "25.1.0-1c11a3d85f",
        "annual_heating_mwh": float(metrics["annual_heating"]),
        "annual_cooling_mwh": float(metrics["annual_cooling"]),
        "average_zone_temperature_c": float(metrics["avg_temp"]),
        "minimum_zone_temperature_c": float(metrics["min_temp"]),
        "maximum_zone_temperature_c": float(metrics["max_temp"]),
    }


def _version(executable):
    result = subprocess.run(
        [str(executable), "--version"], check=True,
        capture_output=True, text=True, timeout=30,
    )
    line = result.stdout.splitlines()[0]
    if not line.startswith(EXPECTED_VERSION):
        raise RuntimeError(f"the configured EnergyPlus must report {EXPECTED_VERSION}")
    return line.split(", Version ", 1)[1]


def _output_requests():
    return """
Output:Variable,*,Zone Mean Air Temperature,Hourly;
Output:Variable,*,Zone Air System Sensible Heating Energy,Hourly;
Output:Variable,*,Zone Air System Sensible Cooling Energy,Hourly;
"""


def _historical_totals(case_id):
    if hashlib.sha256(HISTORICAL_CSV.read_bytes()).hexdigest() != HISTORICAL_CSV_SHA256:
        raise RuntimeError("pinned BESTEST historical results failed SHA-256 verification")
    values = {}
    with HISTORICAL_CSV.open(newline="", encoding="utf-8-sig") as stream:
        for row in csv.reader(stream):
            if len(row) < 2:
                continue
            label = row[0].strip()
            if label == f"Annual Heating Loads {case_id}":
                values["heating"] = float(row[1])
            elif label == f"Annual Cooling Loads {case_id}":
                values["cooling"] = float(row[1])
    if set(values) != {"heating", "cooling"}:
        raise RuntimeError(f"pinned BESTEST historical comparison is missing case {case_id}")
    return values


def run(inputs, parameters):
    request = inputs["request"]
    case_ids = request.get("case_numbers", ["600", "910"])
    if case_ids != ["600", "910"]:
        raise ValueError("the qualification runs both 600 and 910 with fixed shared weather")
    executable = parameters.get("energyplus_executable")
    if not isinstance(executable, str) or not executable:
        raise ValueError("parameters.energyplus_executable must name EnergyPlus 8.8.0")
    version = _version(executable)
    scenarios = []

    for case_id in case_ids:
        with tempfile.TemporaryDirectory(prefix=f"bestest-{case_id}-") as temporary:
            directory = Path(temporary)
            model_path = directory / f"BESTEST-{case_id}-with-hourly-outputs.idf"
            model_path.write_text(
                CASES[case_id].read_text(encoding="utf-8")
                + "\n" + _output_requests(),
                encoding="utf-8",
            )
            subprocess.run(
                [
                    executable, "-x", "-r", "-d", str(directory),
                    "-w", str(WEATHER), str(model_path),
                ],
                # ExpandObjects writes expanded.idf in cwd before moving it to -d.
                cwd=directory, check=True, capture_output=True, text=True, timeout=1200,
            )
            completion = directory / "eplusout.end"
            if not completion.exists() or "EnergyPlus Completed Successfully" not in completion.read_text():
                raise RuntimeError(f"EnergyPlus BESTEST {case_id} run did not complete")
            with (directory / "eplusout.csv").open(newline="", encoding="utf-8-sig") as stream:
                rows = list(csv.DictReader(stream))

        if len(rows) != 8760:
            raise RuntimeError(f"BESTEST {case_id} expected 8760 hourly records, got {len(rows)}")
        first_keys = list(rows[0])
        zone_names = sorted({
            key.split(":Zone Mean Air Temperature", 1)[0]
            for key in first_keys if ":Zone Mean Air Temperature [C]" in key
        })
        if len(zone_names) != 1:
            raise RuntimeError(f"BESTEST {case_id} expected one thermal zone, got {zone_names}")
        zone = zone_names[0]
        temperature_key = f"{zone}:Zone Mean Air Temperature [C](Hourly)"
        heat_key = f"{zone}:Zone Air System Sensible Heating Energy [J](Hourly)"
        cool_key = next(
            key for key in first_keys
            if key.startswith(zone + ":Zone Air System Sensible Cooling Energy [J]")
        )
        hourly = []
        for index, row in enumerate(rows, start=1):
            match = re.search(r"(\d{2})/(\d{2})\s+(\d{2}):00:00", row["Date/Time"])
            if match is None:
                raise RuntimeError(f"unrecognized EnergyPlus timestamp {row['Date/Time']!r}")
            month, day, hour = map(int, match.groups())
            values = (
                float(row[temperature_key]),
                float(row[heat_key]),
                float(row[cool_key]),
            )
            if not all(math.isfinite(value) for value in values):
                raise RuntimeError(f"non-finite result in BESTEST {case_id} at hour {index}")
            hourly.append({
                "hour_index": index,
                "month": month,
                "day": day,
                "hour_ending": hour,
                "mean_air_temperature_c": values[0],
                "sensible_heating_j": max(0.0, values[1]),
                "sensible_cooling_j": max(0.0, values[2]),
            })
        heat_mwh = sum(item["sensible_heating_j"] for item in hourly) / 3_600_000_000.0
        cool_mwh = sum(item["sensible_cooling_j"] for item in hourly) / 3_600_000_000.0
        historical = _historical_totals(case_id)
        scenarios.append({
            "case_number": case_id,
            "case_label": CASE_LABELS[case_id],
            "thermal_mass": "low" if case_id == "600" else "high",
            "upstream_gsr_release_result": _official_release_reference(case_id),
            "zone_name": zone,
            "annual_heating_mwh": heat_mwh,
            "annual_cooling_mwh": cool_mwh,
            "historical_energyplus_25_2_openstudio_3_11_mwh": historical,
            "delta_from_historical_mwh": {
                "heating": heat_mwh - historical["heating"],
                "cooling": cool_mwh - historical["cooling"],
            },
            "temperature_range_c": {
                "minimum": min(item["mean_air_temperature_c"] for item in hourly),
                "maximum": max(item["mean_air_temperature_c"] for item in hourly),
            },
            "hourly": hourly,
        })

    historical_totals = {
        case_id: _historical_totals(case_id)
        for case_id in case_ids
    }

    return {
        "result": {
            "energyplus_version": version,
            "weather": "BESTEST Tucson 725650TYCST",
            "weather_sha256": "1d0402144460a26265555a18a9cdfe4f0f7d9b4f57d6194847af7959b518571f",
            "historical_comparison_tool_versions": "EnergyPlus 25.2.0 / OpenStudio 3.11.0",
            "historical_totals_mwh": historical_totals,
            "upstream_gsr_release": "v25.2 result artifacts, run output reports EnergyPlus 25.1.0-1c11a3d85f",
            "upstream_gsr_cases": {
                case_id: _official_release_reference(case_id)
                for case_id in ("600", "900", "910")
            },
            "duration_hours": 8760,
            "report_interval": "hourly",
            "energy_unit": "MWh",
            "temperature_unit": "degC",
            "scenarios": scenarios,
        }
    }
