"""Independent closed-form plane-channel flow comparison."""
import math


def check(outputs: dict, parameters: dict) -> bool:
    if parameters.get("scope") != "poiseuille-channel-fe":
        return False
    if outputs.get("request") != parameters.get("inputs", {}).get("request"):
        return False
    return all(
        math.isclose(
            float(outputs["result"][key]), float(value),
            rel_tol=float(parameters.get("rtol",1e-10)),
            abs_tol=float(parameters.get("atol",1e-12)),
        )
        for key,value in parameters["reference"].items()
    )
