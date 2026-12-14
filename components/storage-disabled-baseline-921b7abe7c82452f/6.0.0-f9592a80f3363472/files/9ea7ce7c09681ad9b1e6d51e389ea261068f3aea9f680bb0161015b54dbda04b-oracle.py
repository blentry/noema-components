"""Compare the meter and clock to the fixed analytical counterfactual."""

import math


def check(outputs, parameters):
    try:
        ref = parameters["reference"]
        request = parameters["inputs"]["request"]
        trace = outputs["result"]["exchange"]
        return (
            parameters["scope"] == "storage-disabled-baseline"
            and outputs["request"] == request
            and trace["network"] == request["network"]
            and trace["storage_bus"] == request["storage_bus"]
            and trace["mode"] == "disabled"
            and trace["clock_s"] == ref["clock_s"]
            and all(
                type(p) in (float, int)
                and math.isclose(p, target, abs_tol=parameters["atol"], rel_tol=parameters["rtol"])
                for p, target in zip(trace["grid_p_mw"], ref["grid_p_mw"], strict=True)
            )
        )
    except (ArithmeticError, KeyError, TypeError, ValueError):
        return False
