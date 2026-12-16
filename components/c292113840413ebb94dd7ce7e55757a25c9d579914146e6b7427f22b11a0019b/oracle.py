"""Check selected simulation outputs against official BOPTEST reference data."""

import math


def check(outputs, parameters):
    try:
        reference = parameters["reference"]
        inputs = parameters["inputs"]
        scope = parameters["scope"]
        if scope != "BOPTEST BESTEST hydronic heat-pump initialize reference checkpoints":
            return False
        if inputs["request"].get("start_time_s", 0.0) != 0.0:
            return False
        result = outputs["result"]
        atol = float(parameters.get("atol", 1e-6))
        rtol = float(parameters.get("rtol", 1e-8))
        series_by_time = {round(item["time_s"], 8): item for item in result["series"]}
        for checkpoint in reference["checkpoints"]:
            time_s = float(checkpoint["time_s"])
            actual = series_by_time.get(round(time_s, 8))
            if actual is None:
                return False
            for key, expected in checkpoint.items():
                if key == "time_s":
                    continue
                value = actual[key]
                if not math.isfinite(value) or not math.isclose(
                    value, float(expected), rel_tol=rtol, abs_tol=atol
                ):
                    return False
        return True
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
