"""Compare sampled field values against the analytic manufactured solution."""

import math


def check(outputs: dict, parameters: dict) -> bool:
    if parameters["scope"] != "poisson-mesh-study":
        return False
    if outputs.get("request") != parameters["inputs"].get("request", {}):
        return False
    probes = outputs["result"]["levels"][-1]["probe_values"]
    reference = parameters["reference"]["fine_probe_values"]
    if len(probes) != len(reference):
        return False
    for point, expected in zip(probes, reference):
        if not math.isclose(
            float(point["value"]),
            float(expected),
            rel_tol=float(parameters.get("rtol", 0.0)),
            abs_tol=float(parameters.get("atol", 0.001)),
        ):
            return False
    return True
