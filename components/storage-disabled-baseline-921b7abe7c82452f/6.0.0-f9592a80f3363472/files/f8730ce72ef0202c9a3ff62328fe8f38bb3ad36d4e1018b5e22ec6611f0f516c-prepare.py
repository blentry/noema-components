"""Keep the physical feeder and its clock, disconnect both storage injections."""

import math


def run(inputs, parameters):
    request = inputs["request"]
    clock = request["clock_s"]
    steps = len(clock) - 1
    if (
        set(request) != {"network", "storage_bus", "clock_s"}
        or not isinstance(clock, list)
        or steps < 1
        or not all(type(v) in (float, int) and math.isfinite(v) for v in clock)
        or clock[1] <= 0
        or clock != [i * clock[1] for i in range(steps + 1)]
    ):
        raise ValueError("Expected only the feeder, storage bus and a uniform clock from zero")
    return {
        "request": {
            "network": request["network"],
            "storage_bus": request["storage_bus"],
            "storage_schedule": {"battery_p_kw": [0] * steps, "battery_q_kvar": [0] * steps},
        }
    }
