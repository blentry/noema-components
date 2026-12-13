"""Independently check binary controls, their time axis and the selected source."""

from hashlib import sha256
import math
from pathlib import Path


def check(outputs, parameters):
    try:
        result = outputs["result"]
        if result["controller"] != "threshold-zone-temperature" or result["policy"] != {
            "implementation": "urn:noema:component:heat-pump-threshold-policy:3.0.0/delivery/policy",
            "digest": "sha256:" + sha256(Path(__file__).with_name("run.py").read_bytes()).hexdigest(),
        }:
            return False
        if result["units"] != {"time_s": "s", "oveTSet_u": "K", "oveHeaPumY_u": "1", "oveFan_u": "1", "ovePum_u": "1"}:
            return False
        samples = outputs["request"]["samples"]
        if not samples or samples[0]["time_s"] != 0:
            return False
        previous = -1
        for sample, point in zip(samples, result["schedule"], strict=True):
            t, temp = sample["time_s"], sample["predicted_zone_temperature_c"]
            if (sample["occupied"] is not True and sample["occupied"] is not False
                    or any(type(x) not in (int, float) or not math.isfinite(x) for x in (t, temp))
                    or point["time_s"] != t or t <= previous):
                return False
            previous = t
            threshold = 20 if sample["occupied"] else 17
            command = 0 if temp >= threshold else 1
            u = point["controls"]
            if len(u) != 8 or not math.isclose(u["oveTSet_u"], threshold + 273.15, abs_tol=1e-9):
                return False
            if any(u[key + "_activate"] is not True for key in ("oveHeaPumY", "oveFan", "ovePum", "oveTSet")):
                return False
            if any(type(u[key]) not in (float, int) or u[key] != command for key in ("oveHeaPumY_u", "oveFan_u", "ovePum_u")):
                return False
        return True
    except (KeyError, ValueError, IndexError, TypeError, OverflowError):
        return False
