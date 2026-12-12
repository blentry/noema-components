"""Three-hour PAQMON replay through a virtual pump, mass integrator and ADC."""

import hashlib
import json
import math
from datetime import datetime, timedelta

CSV_SHA256 = "6538a4da0abfc9c86e4604670a0a497ea2ad6c5f71c45f425a634981668c97b7"
VREF = 3.3
RESISTANCE = 4.0
MOTOR_K = 0.02
DAMPING = 0.0001 + MOTOR_K**2 / RESISTANCE
TAU_S = 0.0004 / DAMPING
DISPLACEMENT_M3_RAD = 1e-7


def _number(value):
    return type(value) in (float, int) and math.isfinite(value)


def _validate(request):
    if not isinstance(request, dict) or set(request) != {
        "series_id",
        "sensor_column",
        "holdout_start",
        "drive_v",
        "on_s_per_min",
        "min_flow_l_min",
        "gain_v_per_ug",
        "adc_bits",
        "u_volume_rel",
        "u_gain_rel",
    }:
        raise ValueError("Missing or unexpected instrument field")
    if not isinstance(request["series_id"], str) or not request["series_id"].strip():
        raise ValueError("A sample series identifier is required")
    if request["sensor_column"] not in ("PM25_M1", "PM10_N48"):
        raise ValueError("Unsupported PAQMON channel")
    if request["holdout_start"] not in ("2025-09-09 18:00:00", "2025-09-11 16:00:00"):
        raise ValueError("Unsupported Bor holdout window")
    drives = request["drive_v"]
    if (
        not isinstance(drives, list)
        or len(drives) != 3
        or not all(_number(v) and 0 <= v <= 12 for v in drives)
    ):
        raise ValueError("Supply three hourly drive voltages in [0, 12] V")
    for field, low, high in (("adc_bits", 2, 24), ("on_s_per_min", 1, 60)):
        if type(request[field]) is not int or not low <= request[field] <= high:
            raise ValueError(f"{field} must be an integer in [{low}, {high}]")
    for field in ("min_flow_l_min", "gain_v_per_ug"):
        if not _number(request[field]) or request[field] <= 0:
            raise ValueError(f"{field} must be finite and positive")
    for field in ("u_volume_rel", "u_gain_rel"):
        if not _number(request[field]) or not 0 <= request[field] < 1:
            raise ValueError(f"{field} must be a relative standard uncertainty in [0, 1)")


def _calibration(request, upstream):
    training = upstream["training"]
    holdout = upstream["holdout"]
    rows = upstream["holdout_predictions"]
    start = datetime.fromisoformat(request["holdout_start"])
    times = [str(start + timedelta(hours=i)) for i in range(3)]
    if (
        upstream["source"]
        != "Zenodo 10.5281/zenodo.23077840, PAQMON Bor 2025 hourly collocation measurements"
        or upstream["model"] != "reference = intercept + slope * sensor"
        or upstream["sensor_column"] != request["sensor_column"]
        or upstream["reference_column"] != request["sensor_column"].split("_")[0] + "_SEPA"
        or upstream["sensor_unit"] != "µg/m³"
        or upstream["reference_unit"] != "µg/m³"
        or training["start"] != "2025-08-19 12:00:00"
        or training["end"] != "2025-09-01 08:00:00"
        or training["observation_count"] != 309
        or training["hac_lag_hours"] != 24
        or holdout["start"] != times[0]
        or holdout["end"] != times[-1]
        or holdout["observation_count"] != 3
        or [r["timestamp"] for r in rows] != times
    ):
        raise ValueError("Mismatched PAQMON calibration, units or observation times")

    # The port gives both diagonal standard errors and pointwise prediction SEs.
    # Recover the missing cross term at the largest x to limit cancellation.
    se = training["hac_coefficient_standard_errors"]
    residual = training["residual_standard_deviation"]
    low, high = training["sensor_range"]
    if not all(
        _number(v)
        for v in (
            low,
            high,
            training["intercept"],
            training["slope"],
            se["intercept"],
            se["slope"],
            residual,
        )
    ) or not (0 < low < high and min(se["intercept"], se["slope"], residual) > 0):
        raise ValueError("Invalid calibration range or uncertainty")
    for row in rows:
        if not all(
            _number(row[k]) and row[k] > 0
            for k in ("sensor_value", "reference_value", "prediction_standard_error")
        ):
            raise ValueError("Invalid holdout observation")
    a, b = se["intercept"], se["slope"]
    anchor = max(rows, key=lambda r: r["sensor_value"])
    x = anchor["sensor_value"]
    cross = (anchor["prediction_standard_error"] ** 2 - residual**2 - a**2 - (b * x) ** 2) / (2 * x)
    if abs(cross) > a * b:
        raise ValueError("Invalid HAC covariance")
    for row in rows:
        x = row["sensor_value"]
        variance = residual**2 + a**2 + 2 * x * cross + (b * x) ** 2
        if not math.isclose(row["prediction_standard_error"] ** 2, variance, rel_tol=1e-10):
            raise ValueError("Inconsistent PAQMON prediction uncertainty")
    return {**training, "cov_intercept_slope": cross}


def _pump_hour(speed, drive, on):
    # J dω/dt = k V/R - (b + k²/R) ω. Integrate each constant-voltage phase.
    running = MOTOR_K * drive / (RESISTANCE * DAMPING)
    angles = []
    for _ in range(60):
        for target, seconds in ((running, on), (0.0, 60 - on)):
            final = target + (speed - target) * math.exp(-seconds / TAU_S)
            angles.append(target * seconds + TAU_S * (speed - final))
            speed = final
    return speed, math.fsum(angles) * DISPLACEMENT_M3_RAD


def _measurement(request, fit, decoded, volume, lsb, reference):
    se = fit["hac_coefficient_standard_errors"]
    slope = fit["slope"]
    value = fit["intercept"] + slope * decoded
    parts = {
        "fit": math.sqrt(
            se["intercept"] ** 2
            + 2 * decoded * fit["cov_intercept_slope"]
            + (se["slope"] * decoded) ** 2
        ),
        "residual": fit["residual_standard_deviation"],
        "volume": abs(slope * decoded) * request["u_volume_rel"],
        "gain": abs(slope * decoded) * request["u_gain_rel"],
        "adc": abs(slope) * lsb / (math.sqrt(12) * request["gain_v_per_ug"] * volume),
    }
    combined = math.hypot(*parts.values())
    half_width = 1.96 * combined
    return {
        "decoded": decoded,
        "calibrated": value,
        "standard_uncertainties": parts,
        "combined_u": combined,
        "prediction_interval": [value - half_width, value + half_width],
        "error": value - reference,
        "covered": abs(value - reference) <= half_width,
    }


def _sample(request, fit, row, speed, drive):
    end_speed, volume = _pump_hour(speed, drive, request["on_s_per_min"])
    flow = volume * 1000 / 60
    sensor = row["sensor_value"]
    mass = sensor * volume
    voltage = mass * request["gain_v_per_ug"]
    if not math.isfinite(voltage):
        raise ValueError("Non-finite simulated voltage")
    levels = 1 << request["adc_bits"]
    lsb = VREF / levels
    code = levels - 1 if voltage >= VREF else math.floor(voltage / lsb)
    faults = []
    # Equal flow at a periodic operating point can differ by a few ulps.
    minimum = request["min_flow_l_min"]
    if flow < minimum and not math.isclose(flow, minimum, rel_tol=1e-14):
        faults.append("low_flow")
    if voltage >= VREF:
        faults.append("adc_overrange")
    if code == 0:
        faults.append("below_resolution")
    measurement = None
    if not faults:
        decoded = (code + 0.5) * lsb / (request["gain_v_per_ug"] * volume)
        low, high = fit["sensor_range"]
        if low <= sensor <= high and low <= decoded <= high:
            measurement = _measurement(request, fit, decoded, volume, lsb, row["reference_value"])
        else:
            faults.append("outside_calibration")
    return {
        "timestamp": row["timestamp"],
        "sensor_value": sensor,
        "reference_value": row["reference_value"],
        "end_speed_rad_s": end_speed,
        "volume_m3": volume,
        "mean_flow_l_min": flow,
        "integrated_mass_ug": mass,
        "voltage_v": voltage,
        "adc_code": code,
        "faults": faults,
        "measurement": measurement,
    }


def run(inputs, parameters):
    request = inputs["request"]
    _validate(request)
    upstream = inputs["upstream"]
    fit = _calibration(request, upstream)
    samples = []
    speed = 0.0
    for row, drive in zip(upstream["holdout_predictions"], request["drive_v"], strict=True):
        sample = _sample(request, fit, row, speed, drive)
        samples.append(sample)
        speed = sample["end_speed_rad_s"]

    valid = [s["measurement"] for s in samples if s["measurement"] is not None]
    covered = sum(m["covered"] for m in valid)
    faults = {fault for s in samples for fault in s["faults"]}
    decision = "unknown" if faults else "pass"
    if faults - {"outside_calibration"} or covered < len(valid):
        decision = "rejected"
    payload = json.dumps(request, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return {
        "result": {
            "series_id": request["series_id"],
            "processing": "paqmon-pump-adc/1",
            "request_sha256": hashlib.sha256(payload.encode()).hexdigest(),
            "csv_sha256": CSV_SHA256,
            "sensor_column": upstream["sensor_column"],
            "reference_column": upstream["reference_column"],
            "unit": upstream["sensor_unit"],
            "training": fit,
            "samples": samples,
            "valid_count": len(valid),
            "covered_count": covered,
            "rmse": math.sqrt(math.fsum(m["error"] ** 2 for m in valid) / len(valid))
            if valid
            else None,
            "decision": decision,
        }
    }
