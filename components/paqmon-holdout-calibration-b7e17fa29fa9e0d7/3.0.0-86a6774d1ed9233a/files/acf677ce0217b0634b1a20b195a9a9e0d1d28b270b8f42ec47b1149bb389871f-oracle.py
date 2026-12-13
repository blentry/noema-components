"""Compare calibration and holdout metrics against frozen independent references."""

from __future__ import annotations

import math


def _matches(actual, expected, atol: float, rtol: float) -> bool:
    if isinstance(expected, bool) or expected is None or isinstance(expected, str):
        return type(actual) is type(expected) and actual == expected
    if isinstance(expected, (int, float)):
        return (
            isinstance(actual, (int, float))
            and not isinstance(actual, bool)
            and math.isfinite(actual)
            and math.isclose(actual, expected, rel_tol=rtol, abs_tol=atol)
        )
    if isinstance(expected, list):
        return isinstance(actual, list) and len(actual) == len(expected) and all(
            _matches(left, right, atol, rtol)
            for left, right in zip(actual, expected, strict=True)
        )
    if isinstance(expected, dict):
        return isinstance(actual, dict) and actual.keys() == expected.keys() and all(
            _matches(actual[key], value, atol, rtol) for key, value in expected.items()
        )
    return False


def check(outputs: dict, parameters: dict) -> bool:
    request = parameters["inputs"]["request"]
    # The frozen reference already contains each original pair once, alongside its prediction.
    reference = parameters["reference"]
    raw = {
        "sensor_column": request["sensor_column"],
        "reference_column": request["reference_column"],
        "unit": request["sensor_unit"],
        "csv_sha256": reference["model"]["source"]["csv_sha256"],
        "rows": [
            {k: row[k] for k in ("timestamp", "sensor_value", "reference_value")}
            for row in reference["holdout_predictions"]
        ],
    }
    return outputs.get("request") == request and _matches(
        outputs.get("result"),
        dict(reference, observations=raw),
        float(parameters.get("atol", 0.0)),
        float(parameters.get("rtol", 0.0)),
    )
