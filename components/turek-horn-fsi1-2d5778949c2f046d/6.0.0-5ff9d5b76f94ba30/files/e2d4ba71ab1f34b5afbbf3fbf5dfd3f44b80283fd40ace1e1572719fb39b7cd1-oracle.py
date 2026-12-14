"""Independent comparison against published steady FSI1 reference quantities."""

import math


def check(outputs: dict, parameters: dict) -> bool:
    if parameters["scope"] != "turek-horn-fsi1":
        return False
    if outputs.get("request") != parameters["inputs"].get("request", {}):
        return False
    result = outputs["result"]
    for quantity, expected in parameters["reference"].items():
        actual = result.get(quantity)
        if actual is None or not math.isfinite(float(actual)):
            return False
        if not math.isclose(
            float(actual),
            float(expected),
            rel_tol=float(parameters.get("rtol", 0.03)),
            abs_tol=float(parameters.get("atol", 1e-6)),
        ):
            return False
    return True
