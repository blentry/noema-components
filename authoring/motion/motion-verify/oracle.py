from math import isclose


def check(outputs, parameters):
    result, expected = outputs["result"], parameters["reference"]
    trace, score = result["traces"]["step"], result["metrics"]["step"]

    def matches(x, y):
        return isclose(x, y, rel_tol=0.0, abs_tol=parameters["atol"])

    return (
        result["decision"]["verdict"] == expected["verdict"]
        and all(matches(x, y) for k in ("command", "load") for x, y in zip(trace[k], expected[k], strict=True))
        and all(matches(score[k], expected[k]) for k in ("steady_fraction", "settling_s", "overshoot_fraction"))
    )
