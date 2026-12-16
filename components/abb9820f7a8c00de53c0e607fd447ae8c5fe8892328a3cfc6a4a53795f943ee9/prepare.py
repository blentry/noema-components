"""Project a bench replay onto the existing acquisition and signal-chain workflow."""


def run(inputs, parameters):
    request = inputs["request"]
    if not isinstance(request, dict) or set(request) != {"start_sample", "overrides"}:
        raise ValueError("Expected start_sample and frame overrides")
    start = request["start_sample"]
    if type(start) is not int or start not in (3600, 65000, 544792):
        raise ValueError("Choose a fixed record 100 window")
    return {
        "request": {
            "acquisition": {"record": "100", "start_sample": start - 3600, "sample_count": 14400},
            "signal_chain": {"start_sample": start, "sample_count": 10800, "match_tolerance_ms": 80},
        }
    }
