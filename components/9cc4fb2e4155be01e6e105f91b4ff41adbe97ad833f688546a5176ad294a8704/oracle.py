"""Independent exact-reference comparison."""
import math


def check(outputs: dict, parameters: dict) -> bool:
    if parameters.get("scope") != "elastic-bar-fe-study":
        return False
    if outputs.get("request") != parameters.get("inputs", {}).get("request"):
        return False
    result = outputs.get("result", {})
    return all(
        math.isclose(
            float(result[key]), float(value),
            rel_tol=float(parameters.get("rtol", 1e-8)),
            abs_tol=float(parameters.get("atol", 1e-12)),
        )
        for key, value in parameters["reference"].items()
    )
