"""Compare each fixed-coupling scenario with its offline BOPTEST replay reference."""

import math


def check(outputs, parameters):
    try:
        reference = parameters["reference"]
        inputs = parameters["inputs"]
        if parameters["scope"] != "BOPTEST bundled Brussels full-day baseline-feedback-clock-error replay":
            return False
        if outputs["request"]["clock_fault_at_s"] != inputs["request"]["clock_fault_at_s"]:
            return False
        if outputs["request"]["sensor_clock_error_s"] != inputs["request"]["sensor_clock_error_s"]:
            return False
        result = outputs["result"]
        if (result["used_policy"] != inputs["policy"] or outputs["policy"] != inputs["policy"]
                or result["used_policy"]["digest"] != reference["policy_digest"]
                or result["controller"] != reference["controller"]):
            return False
        if result["model"] != reference["model"] or result["weather"] != reference["weather"]:
            return False
        if result["ifc_floor_area_m2"] != reference["ifc_floor_area_m2"]:
            return False
        scenarios = {item["scenario"]: item for item in result["scenarios"]}
        if tuple(scenarios) != ("baseline", "feedback", "clock_fault"):
            return False
        atol = float(parameters.get("atol", 1e-7))
        rtol = float(parameters.get("rtol", 1e-8))
        for name, expected in reference["scenarios"].items():
            actual = scenarios[name]["metrics"]
            for key, value in expected.items():
                if not math.isclose(actual[key], value, rel_tol=rtol, abs_tol=atol):
                    return False
        return True
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
