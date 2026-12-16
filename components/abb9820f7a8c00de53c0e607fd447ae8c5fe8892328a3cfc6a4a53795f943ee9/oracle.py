"""Compare the complete, discrete bench trace and request with the fixed case."""

import json
import math


def _canonical(value):
    return json.dumps(value, allow_nan=False, sort_keys=True)


def check(outputs, parameters):
    try:
        if parameters["scope"] != "medical-device" or set(outputs) != {"request", "result"}:
            return False
        request = parameters["inputs"]["request"]
        reference = parameters["reference"]
        for key in ("atol", "rtol"):
            value = parameters.get(key, 0)
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                return False
        # Event timing uses integer sample indices. Never soften comparisons of
        # wire bytes, ADC codes, state decisions or sample indices with a tolerance.
        return (
            set(request) == {"start_sample", "overrides"}
            and set(reference) == {"software", "measurement", "frames", "assessment"}
            and reference["software"] == "ecg-link/1"
            and reference["measurement"]["start_sample"] == request["start_sample"]
            and len(reference["frames"]) == 30
            and _canonical(outputs) == _canonical({"request": request, "result": reference})
        )
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        return False
