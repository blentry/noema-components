"""Recompute containment and disjointness of the two closed intervals."""

import json
from fractions import Fraction
from hashlib import sha256


def check(values, parameters):
    request, report, actual = values["request"], values["report"], values["actual"]
    if (
        report.get("scope") != request["scope"]
        or report.get("basis") != request["basis"]
    ):
        return False
    expected_physical = {
        "verdict": "unknown",
        "conditions": [
            "the observation is a real independently acquired measurement with the declared lineage",
            "the pinned calibration is valid for this instrument and absolute error bound",
            "the declared coordinates and provenance are correct",
        ],
    }
    if report.get("physical_validation") != expected_physical:
        return False
    try:
        obs, error, cal = (
            request["measurement"],
            request["uncertainty"],
            request["calibration"],
        )
        if (
            not isinstance(obs["source"], bytes)
            or not isinstance(cal["basis"], bytes)
            or obs["simulation"] is not False
            or not obs["acquisition"].strip()
            or not obs["instrument"].strip()
            or not obs["method"].strip()
            or obs["acquisition"] != error["acquisition"]
            or cal["instrument"] != obs["instrument"]
            or cal["unit"] != obs["unit"]
            or error["unit"] != obs["unit"]
            or not actual["acquisitions"]
            or obs["acquisition"] in actual["acquisitions"]
            or any(
                obs[key] != actual[key] for key in ("subject", "unit", "coordinates")
            )
        ):
            raise ValueError("Inapplicable observation")
        material = json.loads(obs["source"])
        if "acquisition" in material and material["acquisition"] != obs["acquisition"]:
            raise ValueError("Wrong acquisition")
        selected = material
        if obs["pointer"] and not obs["pointer"].startswith("/"):
            raise ValueError("Invalid pointer")
        for part in obs["pointer"].split("/")[1:]:
            part = part.replace("~1", "/").replace("~0", "~")
            selected = (
                selected[int(part)] if isinstance(selected, list) else selected[part]
            )

        def f(value):
            if isinstance(value, bool) or not isinstance(value, (int, float, str)):
                raise TypeError("Invalid rational")
            return Fraction(str(value))

        observation, bound, tolerance, prediction = map(
            f, (selected, error["bound"], request["tolerance"], actual["value"])
        )
        if bound < 0 or tolerance < 0:
            raise ValueError("Negative bound")
        lower, upper = observation - bound, observation + bound
        left, right = prediction - tolerance, prediction + tolerance
        if left <= lower and upper <= right:
            verdict, code = "pass", "pass"
        elif right < lower or left > upper:
            verdict, code = "fail", "measurement_mismatch"
        else:
            verdict, code = "unknown", "uncertainty_overlap"
    except (ValueError, KeyError, IndexError, TypeError, ArithmeticError):
        return (
            report.get("decision", {}).get("verdict") == "unknown"
            and report.get("decision", {}).get("code") == "invalid_measurement"
            and "comparison" not in report
        )
    return (
        report.get("decision") == {"verdict": verdict, "code": code}
        and report.get("comparison")
        == {
            "residual": str(abs(prediction - observation)),
            "uncertaintyBound": str(bound),
            "absoluteTolerance": str(tolerance),
        }
        and report.get("materials")
        == {
            "observation": "sha256:" + sha256(obs["source"]).hexdigest(),
            "calibration": "sha256:" + sha256(cal["basis"]).hexdigest(),
        }
        and report.get("coordinate")
        == {
            key: obs[key]
            for key in (
                "subject",
                "unit",
                "coordinates",
                "instrument",
                "acquisition",
                "method",
            )
        }
    )
