"""Keep the physical feeder and its clock, disconnect both storage injections."""

import math


def run(inputs, parameters):
    request = inputs["request"]
    schedule = request["battery_request"]
    hours = schedule["interval_hours"]
    period = request["controller"]["sample_period_s"]
    steps = len(schedule["load_kw"])
    if (
        not steps
        or not all(type(v) in (float, int) and math.isfinite(v) and v > 0 for v in (hours, period))
        or not math.isclose(hours * 3600, period, abs_tol=1e-9, rel_tol=0)
    ):
        raise ValueError("Expected one positive clock for dispatch and control")
    return {
        "request": {
            "network": request["network"],
            "storage_bus": request["storage_bus"],
            "storage_schedule": {"battery_p_kw": [0] * steps, "battery_q_kvar": [0] * steps},
        }
    }
