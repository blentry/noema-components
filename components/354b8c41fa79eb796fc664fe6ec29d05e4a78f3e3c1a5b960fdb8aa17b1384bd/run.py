"""Exact guard bands for an explicitly declared calibrated observation coordinate."""

import json
from fractions import Fraction
from hashlib import sha256


def q(value):
    if type(value) not in (int, float, str):
        raise ValueError("Expected a finite rational scalar")
    return Fraction(str(value))


def run(values, parameters):
    request = values["request"]
    report = {
        "scope": request["scope"],
        "basis": request["basis"],
        "physical_validation": {
            "verdict": "unknown",
            "conditions": [
                "the observation is a real independently acquired measurement with the declared lineage",
                "the pinned calibration is valid for this instrument and absolute error bound",
                "the declared coordinates and provenance are correct",
            ],
        },
    }
    try:
        observed, uncertainty, calibration = (
            request[key] for key in ("measurement", "uncertainty", "calibration")
        )
        actual = values["actual"]
        for key in ("subject", "unit", "coordinates"):
            if observed[key] != actual[key]:
                raise ValueError("Measurement coordinates differ")
        if (
            observed["simulation"] is not False
            or not observed["acquisition"].strip()
            or not observed["method"].strip()
            or not observed["instrument"].strip()
            or calibration["instrument"] != observed["instrument"]
            or calibration["unit"] != observed["unit"]
            or uncertainty["unit"] != observed["unit"]
            or uncertainty["acquisition"] != observed["acquisition"]
            or not isinstance(observed["source"], bytes)
            or not isinstance(calibration["basis"], bytes)
        ):
            raise ValueError("Invalid measurement, calibration or uncertainty binding")
        if (
            not actual["acquisitions"]
            or observed["acquisition"] in actual["acquisitions"]
        ):
            raise ValueError(
                "Prediction provenance is unknown or shares the observation acquisition"
            )
        raw = json.loads(observed["source"])
        if "acquisition" in raw and raw["acquisition"] != observed["acquisition"]:
            raise ValueError("Observation material has a different acquisition")
        value = raw
        pointer = observed["pointer"]
        if pointer and not pointer.startswith("/"):
            raise ValueError("Expected JSON Pointer")
        for token in pointer.split("/")[1:]:
            token = token.replace("~1", "/").replace("~0", "~")
            value = value[int(token)] if isinstance(value, list) else value[token]
        centre, radius, tolerance = (
            q(value),
            q(uncertainty["bound"]),
            q(request["tolerance"]),
        )
        if min(radius, tolerance) < 0:
            raise ValueError("Negative absolute bound")
        residual = abs(centre - q(actual["value"]))
        if residual + radius <= tolerance:
            verdict, code = "pass", "pass"
        elif residual - radius > tolerance:
            verdict, code = "fail", "measurement_mismatch"
        else:
            verdict, code = "unknown", "uncertainty_overlap"
        report.update(
            decision={"verdict": verdict, "code": code},
            comparison={
                "residual": str(residual),
                "uncertaintyBound": str(radius),
                "absoluteTolerance": str(tolerance),
            },
            materials={
                "observation": "sha256:" + sha256(observed["source"]).hexdigest(),
                "calibration": "sha256:" + sha256(calibration["basis"]).hexdigest(),
            },
            coordinate={
                key: observed[key]
                for key in (
                    "subject",
                    "unit",
                    "coordinates",
                    "instrument",
                    "acquisition",
                    "method",
                )
            },
        )
    except (ValueError, KeyError, IndexError, TypeError, ArithmeticError) as exc:
        report["decision"] = {
            "verdict": "unknown",
            "code": "invalid_measurement",
            "detail": str(exc),
        }
    return {"result": report}
