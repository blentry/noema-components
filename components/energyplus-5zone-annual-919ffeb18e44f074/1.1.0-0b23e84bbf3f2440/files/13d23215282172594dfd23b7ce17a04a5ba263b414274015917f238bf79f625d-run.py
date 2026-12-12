"""Run the upstream EnergyPlus five-zone example for the full annual weather file."""

import csv
import hashlib
import math
import re
import subprocess
import tempfile
from pathlib import Path


COMPONENT_DIR = Path(__file__).resolve().parent
RESOURCES = COMPONENT_DIR / "resources"
IDF_PATH = RESOURCES / "5ZoneAirCooled.idf"
WEATHER_PATH = RESOURCES / "Chicago-OHare-TMY3.epw"
IDF_SHA256 = "484f62a837b926aba89e287b954888743eb543c59a0506cfb1139ee8fd4a69c5"
WEATHER_SHA256 = "3cc3dc0c7bcc93e7203e8d9aab657d384315f5a0c86cdede23f792d437a0309f"
VERSION_PREFIX = "EnergyPlus, Version 26.2.0-4bd7a1f26f"
ZONES = ("SPACE1-1", "SPACE2-1", "SPACE3-1", "SPACE4-1", "SPACE5-1")


def _number(value, name):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a finite number") from None
    if not math.isfinite(number):
        raise ValueError(f"{name} must be a finite number")
    return number


def _sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _version(executable):
    completed = subprocess.run(
        [str(executable), "--version"],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    first_line = completed.stdout.splitlines()[0] if completed.stdout else ""
    if not first_line.startswith(VERSION_PREFIX):
        raise RuntimeError(
            "the configured EnergyPlus binary must report " + VERSION_PREFIX
        )
    return first_line.split(", Version ", 1)[1]


def _output_requests():
    requests = [
        "Output:Variable,*,Site Outdoor Air Drybulb Temperature,Hourly;",
        "Output:Meter,Electricity:Facility,Hourly;",
    ]
    for zone in ZONES:
        requests.extend(
            (
                f"Output:Variable,{zone},Zone Mean Air Temperature,Hourly;",
                f"Output:Variable,{zone},Zone Air System Sensible Heating Rate,Hourly;",
                f"Output:Variable,{zone},Zone Air System Sensible Cooling Rate,Hourly;",
            )
        )
    return "\n\n".join(requests) + "\n"


def _csv_value(row, key):
    if key not in row:
        raise RuntimeError(f"EnergyPlus result is missing required output {key!r}")
    return _number(row[key], key)


def run(inputs, parameters):
    request = inputs["request"]
    if request.get("run_period", "annual") != "annual":
        raise ValueError("the pinned 5ZoneAirCooled case runs its full annual period")
    if _sha256(IDF_PATH) != IDF_SHA256:
        raise RuntimeError("the pinned EnergyPlus example IDF failed its SHA-256 check")
    if _sha256(WEATHER_PATH) != WEATHER_SHA256:
        raise RuntimeError("the pinned Chicago TMY3 weather file failed its SHA-256 check")
    executable = parameters.get("energyplus_executable")
    if not isinstance(executable, str) or not executable:
        raise ValueError("parameters.energyplus_executable must name EnergyPlus 26.2.0")
    version = _version(executable)

    with tempfile.TemporaryDirectory(prefix="energyplus-five-zone-") as temporary:
        work = Path(temporary)
        idf_path = work / "5ZoneAirCooled-with-hourly-outputs.idf"
        idf_path.write_text(IDF_PATH.read_text(encoding="utf-8") + "\n" + _output_requests())
        completed = subprocess.run(
            [
                executable,
                "--annual",
                "--readvars",
                "--output-directory",
                str(work),
                "--weather",
                str(WEATHER_PATH),
                str(idf_path),
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=int(parameters.get("timeout_s", 1800)),
        )
        completion = work / "eplusout.end"
        if not completion.exists() or "EnergyPlus Completed Successfully" not in completion.read_text(encoding="utf-8"):
            raise RuntimeError("EnergyPlus did not report successful completion")
        csv_path = work / "eplusout.csv"
        with csv_path.open(newline="", encoding="utf-8-sig") as stream:
            reader = csv.DictReader(stream)
            if not reader.fieldnames:
                raise RuntimeError("EnergyPlus produced an empty hourly output file")
            rows = list(reader)

    if len(rows) != 8760:
        raise RuntimeError(f"expected 8760 annual hourly records, received {len(rows)}")
    series = []
    for hour_index, row in enumerate(rows, start=1):
        match = re.search(r"(\d{2})/(\d{2})\s+(\d{2}):00:00", row["Date/Time"])
        if match is None:
            raise RuntimeError(f"could not read EnergyPlus timestamp {row['Date/Time']!r}")
        month, day, hour = map(int, match.groups())
        zone_temperatures = {}
        zone_heating = {}
        zone_cooling = {}
        for zone in ZONES:
            zone_temperatures[zone] = _csv_value(
                row, f"{zone}:Zone Mean Air Temperature [C](Hourly)"
            )
            zone_heating[zone] = _csv_value(
                row, f"{zone}:Zone Air System Sensible Heating Rate [W](Hourly)"
            )
            zone_cooling[zone] = _csv_value(
                row, f"{zone}:Zone Air System Sensible Cooling Rate [W](Hourly)"
            )
        electricity_j = _csv_value(row, "Electricity:Facility [J](Hourly) ")
        series.append(
            {
                "hour_index": hour_index,
                "month": month,
                "day": day,
                "hour_ending": hour,
                "outdoor_temperature_c": _csv_value(
                    row, "Environment:Site Outdoor Air Drybulb Temperature [C](Hourly)"
                ),
                "zone_mean_air_temperature_c": zone_temperatures,
                "zone_sensible_heating_w": zone_heating,
                "zone_sensible_cooling_w": zone_cooling,
                "facility_electricity_kwh": electricity_j / 3_600_000.0,
            }
        )

    heating_kwh = sum(sum(row["zone_sensible_heating_w"].values()) for row in series) / 1000.0
    cooling_kwh = sum(sum(row["zone_sensible_cooling_w"].values()) for row in series) / 1000.0
    electricity_kwh = sum(row["facility_electricity_kwh"] for row in series)
    temperature_range = {
        zone: {
            "minimum_c": min(row["zone_mean_air_temperature_c"][zone] for row in series),
            "maximum_c": max(row["zone_mean_air_temperature_c"][zone] for row in series),
        }
        for zone in ZONES
    }
    return {
        "result": {
            "model": "EnergyPlus 5ZoneAirCooled",
            "energyplus_version": version,
            "weather": "Chicago O'Hare TMY3",
            "run_period": "annual",
            "report_interval": "hourly",
            "units": {
                "temperature": "degC",
                "sensible_rate": "W",
                "electricity": "kWh per hour",
                "annual_energy": "kWh",
            },
            "annual_energy_kwh": {
                "facility_electricity": electricity_kwh,
                "five_zone_sensible_heating": heating_kwh,
                "five_zone_sensible_cooling": cooling_kwh,
            },
            "zone_temperature_range_c": temperature_range,
            "series": series,
        }
    }
