"""Audit both supplied inputs and the replay against independent Bor references."""

import hashlib
import json
import math
from datetime import datetime, timedelta

# PAQMON Bor, doi:10.5281/zenodo.23077840 (CC BY 4.0, attribution in component.json).
# B1 regression and HAC constants derived directly from the 309 CSV rows by
# the Decimal normal-equation and rolling-window computation in test_component.
B1 = {
    "PM25_M1": {
        "sensor": "PAQMON 1.0 M1 (NOVA SDS011)",
        "reference_column": "PM25_SEPA",
        "fraction": "PM2.5",
        "sensor_range": [0.86578125, 34.44046875],
        "intercept": 4.240016649463711,
        "slope": 1.2876443998850888,
        "covariance": (0.3609945469634431, -0.061015619836817414, 0.021579952070585443),
        "residual_standard_deviation": 4.208545524285076,
    },
    "PM10_N48": {
        "sensor": "PAQMON 1.0 N48 (NOVA SDS011)",
        "reference_column": "PM10_SEPA",
        "fraction": "PM10",
        "sensor_range": [2.02796875, 56.37328125],
        "intercept": 5.909589458971129,
        "slope": 2.721653841694753,
        "covariance": (8.315334192355518, -0.7593609350129628, 0.1685215624709845),
        "residual_standard_deviation": 17.309162347437702,
    },
}

# Three consecutive hourly (raw indication, GRIMM reference) pairs per block.
B2 = {
    "2025-09-09 18:00:00": {
        "PM25_M1": [(9.24473214285714, 15.24), (8.95828125, 16.68), (25.67296875, 43.45)],
        "PM10_N48": [(11.6075426136364, 42.87), (12.18828125, 65.3), (34.49296875, 200.59)],
    },
    "2025-09-11 16:00:00": {
        "PM25_M1": [(15.37703125, 20.1), (18.1371875, 20.36), (51.9275, 27.92)],
        "PM10_N48": [(14.2809375, 29.86), (14.91078125, 28.26), (30.8096875, 35.06)],
    },
}


def _matches(value, expected):
    if isinstance(expected, dict):
        return (
            isinstance(value, dict)
            and expected.keys() == value.keys()
            and all(_matches(value[k], v) for k, v in expected.items())
        )
    if isinstance(expected, list):
        return (
            isinstance(value, list)
            and len(value) == len(expected)
            and all(_matches(a, b) for a, b in zip(value, expected))
        )
    if type(expected) is float:
        return type(value) in (int, float) and math.isclose(
            value, expected, rel_tol=1e-11, abs_tol=1e-11
        )
    return type(value) is type(expected) and value == expected


def _valid_request(r):
    if set(r) != {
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
        return False
    drives = r["drive_v"]
    numbers = [*drives, r["min_flow_l_min"], r["gain_v_per_ug"], r["u_volume_rel"], r["u_gain_rel"]]
    return (
        isinstance(r["series_id"], str)
        and bool(r["series_id"].strip())
        and isinstance(drives, list)
        and len(drives) == 3
        and all(type(x) in (float, int) and math.isfinite(x) for x in numbers)
        and min(drives) >= 0
        and max(drives) <= 12
        and r["min_flow_l_min"] > 0
        and r["gain_v_per_ug"] > 0
        and 0 <= r["u_volume_rel"] < 1
        and 0 <= r["u_gain_rel"] < 1
        and type(r["on_s_per_min"]) is int
        and 1 <= r["on_s_per_min"] <= 60
        and type(r["adc_bits"]) is int
        and 2 <= r["adc_bits"] <= 24
    )


def _estimate(r, fit, x, dx, reference):
    # dx is the width in raw concentration of the observed ADC bin.
    a, b = fit["intercept"], fit["slope"]
    va, cab, vb = fit["covariance"]
    fit_variance = va + x * (2 * cab + x * vb)
    variances = {
        "fit": fit_variance,
        "residual": fit["residual_standard_deviation"] ** 2,
        "volume": (b * x * r["u_volume_rel"]) ** 2,
        "gain": (b * x * r["u_gain_rel"]) ** 2,
        "adc": (dx * b) ** 2 / 12,
    }
    u = math.sqrt(sum(variances.values()))
    y = a + b * x
    left, right = y - 1.96 * u, y + 1.96 * u
    return {
        "decoded": x,
        "calibrated": y,
        "standard_uncertainties": {k: math.sqrt(v) for k, v in variances.items()},
        "combined_u": u,
        "prediction_interval": [left, right],
        "error": y - reference,
        "covered": left <= reference <= right,
    }


def _audit(r, records):
    sensor = r["sensor_column"]
    start = datetime.fromisoformat(r["holdout_start"])
    pairs = B2[r["holdout_start"]][sensor]
    fit = B1[sensor]
    samples = []
    errors = []
    hits = 0
    decision = "pass"
    on = r["on_s_per_min"]
    levels = 2 ** r["adc_bits"]
    # Periodic fixed point after a minute. The initial-speed term after
    # sixty cycles is exp(-1800), below double precision.
    speed_per_volt = 25 * math.expm1(on / 2) / math.expm1(30)
    previous = 0.0
    for hour, (raw, reference) in enumerate(pairs):
        volts = r["drive_v"][hour]
        speed = volts * speed_per_volt
        # Integrate the torque balance over the hour, including the speed
        # carried over from the last sample when the drive changes.
        volume = (1500 * volts * on + 2 * (previous - speed)) / 1e7
        previous = speed
        flow = volume / 0.06
        mass = volume * raw
        voltage = r["gain_v_per_ug"] * mass
        # Verify the analog stage first, then quantize its recorded output.
        # Independent integration can land one ulp either side of a bin edge.
        signal = records[hour]["voltage_v"]
        if not math.isfinite(signal) or not math.isclose(signal, voltage, rel_tol=1e-13):
            raise ValueError("Analog signal disagrees with the integrated sample")
        count = levels if signal >= 3.3 else int(signal * levels / 3.3)
        faults = []
        if flow < r["min_flow_l_min"] and not math.isclose(
            flow, r["min_flow_l_min"], rel_tol=1e-14
        ):
            faults.append("low_flow")
        if count >= levels:
            faults.append("adc_overrange")
        if count == 0:
            faults.append("below_resolution")
        measurement = None
        if faults:
            decision = "rejected"
        else:
            width = 3.3 / (levels * volume * r["gain_v_per_ug"])
            decoded = (count + 0.5) * width
            low, high = fit["sensor_range"]
            if min(raw, decoded) < low or max(raw, decoded) > high:
                faults.append("outside_calibration")
                if decision == "pass":
                    decision = "unknown"
            else:
                measurement = _estimate(r, fit, decoded, width, reference)
                errors.append(measurement["error"])
                hits += measurement["covered"]
                if not measurement["covered"]:
                    decision = "rejected"
        samples.append(
            {
                "timestamp": str(start + timedelta(hours=hour)),
                "sensor_value": raw,
                "reference_value": reference,
                "end_speed_rad_s": speed,
                "volume_m3": volume,
                "mean_flow_l_min": flow,
                "integrated_mass_ug": mass,
                "voltage_v": voltage,
                "adc_code": min(count, levels - 1),
                "faults": faults,
                "measurement": measurement,
            }
        )
    payload = json.dumps(r, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return {
        "series_id": r["series_id"],
        "processing": "paqmon-pump-adc/2",
        "request_sha256": hashlib.sha256(payload.encode()).hexdigest(),
        "model": {
            "object": {
                "site": "AQMS Bor Institute IRM",
                "sensor": fit["sensor"],
                "reference": "GRIMM EDM180",
                "fraction": fit["fraction"],
            },
            "variables": {
                "sensor": {"column": sensor, "unit": "µg/m³"},
                "reference": {"column": fit["reference_column"], "unit": "µg/m³"},
                "intercept": {"unit": "µg/m³"},
                "slope": {"unit": "1"},
            },
            "relation": "reference = intercept + slope * sensor",
            "coefficients": {"intercept": fit["intercept"], "slope": fit["slope"]},
            "uncertainty": {
                "method": "Newey-West HAC, Bartlett, n/(n-2)",
                "lag_hours": 24,
                "coefficient_covariance": {
                    "intercept_intercept": fit["covariance"][0],
                    "intercept_slope": fit["covariance"][1],
                    "slope_slope": fit["covariance"][2],
                },
                "residual_standard_deviation": fit["residual_standard_deviation"],
            },
            "applicability": {
                "sampling_interval_hours": 1,
                "sensor_range": fit["sensor_range"],
                "use": "offline_temporal_holdout_method_test_only",
            },
            "source": {
                "doi": "10.5281/zenodo.23077840",
                "csv_sha256": "6538a4da0abfc9c86e4604670a0a497ea2ad6c5f71c45f425a634981668c97b7",
                "fit": "ordinary_least_squares",
                "training_start": "2025-08-19 12:00:00",
                "training_end": "2025-09-01 08:00:00",
                "observation_count": 309,
            },
        },
        "samples": samples,
        "valid_count": len(errors),
        "covered_count": hits,
        "rmse": math.sqrt(sum(e * e for e in errors) / len(errors)) if errors else None,
        "decision": decision,
    }


def check(outputs, parameters):
    try:
        request = outputs["request"]
        result = outputs["result"]
        if not _valid_request(request):
            return False
        expected = _audit(request, result["samples"])
        model = expected["model"]
        observations = {
            "sensor_column": request["sensor_column"],
            "reference_column": model["variables"]["reference"]["column"],
            "unit": "µg/m³",
            "csv_sha256": model["source"]["csv_sha256"],
            "rows": [
                {key: sample[key] for key in ("timestamp", "sensor_value", "reference_value")}
                for sample in expected["samples"]
            ],
        }
        return (
            _matches(outputs["model"], model)
            and outputs["model"] == result["model"]
            and _matches(outputs["observations"], observations)
            and _matches(result, expected)
        )
    except (KeyError, IndexError, TypeError, ValueError, ArithmeticError):
        return False
