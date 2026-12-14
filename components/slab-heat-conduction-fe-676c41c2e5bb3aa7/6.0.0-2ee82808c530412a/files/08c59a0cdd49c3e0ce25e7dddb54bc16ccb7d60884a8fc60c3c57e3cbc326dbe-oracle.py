"""Compare the NAFEMS T3 point temperature with the published benchmark value."""
import math


def check(outputs: dict, parameters: dict) -> bool:
    if parameters.get("scope") != "NAFEMS T3":
        return False
    if outputs.get("request") != parameters.get("inputs", {}).get("request"):
        return False
    actual = float(outputs["result"]["probe_temperature_c"])
    expected = float(parameters["reference"]["probe_temperature_c"])
    return math.isclose(
        actual,
        expected,
        rel_tol=float(parameters.get("rtol", 0.01)),
        abs_tol=float(parameters.get("atol", 0.0)),
    )
