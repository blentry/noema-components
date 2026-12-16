"""Compare all free and held coefficients to the fixed closed forms."""

from math import isclose


def check(outputs, parameters):
    result, exact = outputs["result"], parameters["reference"]

    def same(x, y):
        if isinstance(y, list):
            return len(x) == len(y) and all(same(a, b) for a, b in zip(x, y))
        return isclose(x, y, abs_tol=parameters["atol"], rel_tol=0)

    return (
        result["G"].keys() == exact["G"].keys()
        and same(result["F"], exact["F"])
        and all(same(result["G"][key], column) for key, column in exact["G"].items())
    )
