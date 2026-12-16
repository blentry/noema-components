"""Compare every interval and both totals against the frozen meter exercise."""

import math


def check(outputs, parameters):
    try:
        expected, actual = parameters["reference"], outputs["result"]
        if (
            parameters["scope"] != "storage-economic-comparison"
            or any(
                outputs[key] != parameters["inputs"][key]
                for key in ("request", "active", "baseline")
            )
            or expected.keys() != actual.keys()
            or expected["operating_status"] != actual["operating_status"]
        ):
            return False
        for key in (
            "active_cost",
            "baseline_cost",
            "savings",
            "active_interval_cost",
            "baseline_interval_cost",
        ):
            numbers = (
                zip(actual[key], expected[key], strict=True)
                if key.endswith("interval_cost")
                else [(actual[key], expected[key])]
            )
            for value, target in numbers:
                if type(value) not in (float, int) or not math.isclose(
                    value, target, abs_tol=1e-10, rel_tol=1e-10
                ):
                    return False
        return True
    except (ArithmeticError, AttributeError, KeyError, TypeError, ValueError):
        return False
