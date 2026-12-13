"""Binary thermostat for the hydronic heat-pump input contract."""

from hashlib import sha256
import math
from pathlib import Path


def run(inputs, parameters):
    samples = inputs["request"]["samples"]
    if not isinstance(samples, list) or not samples or parameters:
        raise ValueError("Expected at least one sample and no thermostat overrides")
    schedule = []
    for sample in samples:
        time = sample["time_s"]
        temperature = sample["predicted_zone_temperature_c"]
        if (not isinstance(sample["occupied"], bool)
                or any(type(x) not in (float, int) or not math.isfinite(x) for x in (time, temperature))
                or (time <= schedule[-1]["time_s"] if schedule else time != 0)):
            raise ValueError("Expected finite, increasing samples from t=0 and boolean occupancy")
        target = 20.0 if sample["occupied"] else 17.0
        command = float(temperature < target)
        schedule.append({"time_s": time, "controls": {
            "oveFan_activate": True, "oveFan_u": command,
            "ovePum_activate": True, "ovePum_u": command,
            "oveHeaPumY_activate": True, "oveHeaPumY_u": command,
            "oveTSet_activate": True, "oveTSet_u": target + 273.15,
        }})
    return {"result": {
        "controller": "threshold-zone-temperature",
        "policy": {
            "implementation": "urn:noema:component:heat-pump-threshold-policy:3.0.0/delivery/policy",
            "digest": "sha256:" + sha256(Path(__file__).read_bytes()).hexdigest(),
        },
        "schedule": schedule,
        "units": {"time_s": "s", "oveTSet_u": "K", "oveHeaPumY_u": "1", "oveFan_u": "1", "ovePum_u": "1"},
    }}
