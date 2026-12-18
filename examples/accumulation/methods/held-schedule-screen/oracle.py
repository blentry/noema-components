"""Fixed one-step integrators: unit period, unit gain and initial state zero."""

from math import isclose


def check(outputs, parameters):
    decision = outputs["decision"]
    expected = parameters["reference"]
    for key, value in expected["decision"].items():
        if decision[key] != value:
            return False
    if decision["physical_applicability"] != "unknown" or decision["cost_unit"] != "credit":
        return False
    seen = set()
    for row in outputs["rows"]:
        name = row["plan"]
        if name in seen or row["scenario"] != "nominal":
            return False
        seen.add(name)
        value, verdict = expected["ends"][name]
        states = row["trajectory"]["states"]
        if (len(states) != 2 or states[0] != [0] or len(states[1]) != 1
                or not isclose(states[1][0], value, abs_tol=2e-11, rel_tol=2e-9)
                or row["report"]["verdict"] != verdict):
            return False
    return seen == expected["ends"].keys()
