"""Project the instrument protocol onto the PAQMON temporal calibration port."""

from datetime import datetime, timedelta


def run(inputs, parameters):
    request = inputs["request"]
    sensor = request["sensor_column"]
    start = request["holdout_start"]
    if sensor not in ("PM25_M1", "PM10_N48"):
        raise ValueError("Choose a supported PAQMON channel")
    if start not in ("2025-09-09 18:00:00", "2025-09-11 16:00:00"):
        raise ValueError("Choose a pinned three-hour Bor replay")
    return {
        "request": {
            "sensor_column": sensor,
            "reference_column": sensor.split("_")[0] + "_SEPA",
            "sensor_unit": "µg/m³",
            "reference_unit": "µg/m³",
            "training_start": "2025-08-19 12:00:00",
            "training_end": "2025-09-01 08:00:00",
            "holdout_start": start,
            "holdout_end": str(datetime.fromisoformat(start) + timedelta(hours=2)),
        }
    }
