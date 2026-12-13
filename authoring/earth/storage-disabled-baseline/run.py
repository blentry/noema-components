"""Read the sending-end meter of the disabled-storage AC counterfactual."""

import math


def run(inputs, parameters):
    request = inputs["request"]
    period = request["controller"]["sample_period_s"]
    snapshots = inputs["network"]["snapshots"]
    if len(snapshots) != len(request["battery_request"]["load_kw"]):
        raise ValueError("Missing AC samples")
    for tick, row in enumerate(snapshots):
        if (
            row["snapshot"] != tick
            or row["storage_p_mw"] != 0
            or row["storage_q_mvar"] != 0
            or not math.isfinite(row["grid_p_mw"])
        ):
            raise ValueError("Expected ordered AC samples with storage P and Q both zero")
    return {
        "result": {
            "exchange": {
                "mode": "disabled",
                "network": request["network"],
                "storage_bus": request["storage_bus"],
                "clock_s": [i * period for i in range(len(snapshots) + 1)],
                "grid_p_mw": [row["grid_p_mw"] for row in snapshots],
            }
        }
    }
