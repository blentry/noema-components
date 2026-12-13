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


def _validate_model(model, sensor):
    fraction, device = sensor.split("_")
    coefficients = model["coefficients"]
    uncertainty = model["uncertainty"]
    covariance = uncertainty["coefficient_covariance"]
    limits = model["applicability"]
    if (
        model["object"] != {
            "site": "AQMS Bor Institute IRM",
            "sensor": f"PAQMON 1.0 {device} (NOVA SDS011)",
            "reference": "GRIMM EDM180",
            "fraction": {"PM25": "PM2.5", "PM10": "PM10"}[fraction],
        }
        or model["variables"] != {
            "sensor": {"column": sensor, "unit": "µg/m³"},
            "reference": {"column": fraction + "_SEPA", "unit": "µg/m³"},
            "intercept": {"unit": "µg/m³"},
            "slope": {"unit": "1"},
        }
        or model["relation"] != "reference = intercept + slope * sensor"
        or model["source"] != {
            "doi": "10.5281/zenodo.23077840",
            "csv_sha256": CSV_SHA256,
            "fit": "ordinary_least_squares",
            "training_start": "2025-08-19 12:00:00",
            "training_end": "2025-09-01 08:00:00",
            "observation_count": 309,
        }
        or type(limits["sampling_interval_hours"]) is not int
        or limits["sampling_interval_hours"] != 1
        or limits["use"] != "offline_temporal_holdout_method_test_only"
        or uncertainty["method"] != "Newey-West HAC, Bartlett, n/(n-2)"
        or uncertainty["lag_hours"] != 24
    ):
        raise ValueError("PAQMON model does not describe the requested Bor calibration")

    low, high = limits["sensor_range"]
    residual = uncertainty["residual_standard_deviation"]
    var_a = covariance["intercept_intercept"]
    var_b = covariance["slope_slope"]
    cross = covariance["intercept_slope"]
    values = (low, high, coefficients["intercept"], coefficients["slope"], residual, var_a, var_b, cross)
    if not all(map(_number, values)) or not (0 < low < high and min(residual, var_a, var_b) > 0):
        raise ValueError("Invalid PAQMON coefficients, range or uncertainty")
    if abs(cross) > math.sqrt(var_a) * math.sqrt(var_b):
        raise ValueError("Invalid HAC coefficient covariance")


def _observations(observations, request):
    sensor = request["sensor_column"]
    if (
        observations["sensor_column"] != sensor
        or observations["reference_column"] != sensor.split("_")[0] + "_SEPA"
        or observations["unit"] != "µg/m³"
        or observations["csv_sha256"] != CSV_SHA256
    ):
        raise ValueError("Observations do not describe the requested Bor channel")
    rows = observations["rows"]
    first = datetime.fromisoformat(request["holdout_start"])
    if not isinstance(rows, list) or len(rows) != 3:
        raise ValueError("Three PAQMON observations are required")
    for hour, row in enumerate(rows):
        if set(row) != {"timestamp", "sensor_value", "reference_value"}:
            raise ValueError("Supply raw observations, not fitted predictions")
        if row["timestamp"] != str(first + timedelta(hours=hour)) or not all(
            _number(row[k]) and row[k] > 0 for k in ("sensor_value", "reference_value")
        ):
            raise ValueError("Mismatched or invalid PAQMON observation")
    return rows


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


def _measurement(request, model, decoded, volume, lsb, reference):
    coefficients = model["coefficients"]
    uncertainty = model["uncertainty"]
    covariance = uncertainty["coefficient_covariance"]
    slope = coefficients["slope"]
    value = coefficients["intercept"] + slope * decoded
    parts = {
        "fit": math.sqrt(
            covariance["intercept_intercept"]
            + 2 * decoded * covariance["intercept_slope"]
            + decoded**2 * covariance["slope_slope"]
        ),
        "residual": uncertainty["residual_standard_deviation"],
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


def _sample(request, model, row, speed, drive):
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
        low, high = model["applicability"]["sensor_range"]
        if low <= sensor <= high and low <= decoded <= high:
            measurement = _measurement(request, model, decoded, volume, lsb, row["reference_value"])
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
    try:
        model = inputs["model"]
        _validate_model(model, request["sensor_column"])
        rows = _observations(inputs["observations"], request)
    except (KeyError, TypeError, OverflowError) as error:
        raise ValueError("Missing or malformed PAQMON model or observations") from error
    samples = []
    speed = 0.0
    for row, drive in zip(rows, request["drive_v"], strict=True):
        sample = _sample(request, model, row, speed, drive)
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
            "processing": "paqmon-pump-adc/2",
            "request_sha256": hashlib.sha256(payload.encode()).hexdigest(),
            "model": model,
            "samples": samples,
            "valid_count": len(valid),
            "covered_count": covered,
            "rmse": math.sqrt(math.fsum(m["error"] ** 2 for m in valid) / len(valid))
            if valid
            else None,
            "decision": decision,
        }
    }
