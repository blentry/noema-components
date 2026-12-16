"""Reconstruct each boundary from the previous reported boundary and its inputs."""

from math import isclose, isfinite


def check(outputs, parameters):
    try:
        value = outputs["report"]["value"]
        sequence, result = outputs["sequence"], outputs["trajectory"]
        states, samples = result["states"], sequence["samples"]
        n = len(result["state_units"])
        if (
            not n or not samples or len(states) != len(samples) + 1
            or states[0] != sequence["initial"] or sequence["hold"] != "zoh"
            or result["conditions"] != value["conditions"]
            or any(result[key] != value[key] or result[key] != sequence[key]
                   for key in ("state_units", "channel_units", "hold", "dt_s"))
            or any(len(x) != n or not all(type(v) in (int, float) and isfinite(v) for v in x)
                   for x in states)
            or value["G"].keys() != sequence["channel_units"].keys()
            or len(value["F"]) != n or any(len(col) != n for col in value["G"].values())
        ):
            return False
        for k, u in enumerate(samples):
            if u.keys() != value["G"].keys() or any(type(v) not in (int, float) or not isfinite(v) for v in u.values()):
                return False
            for i, row in enumerate(value["F"]):
                free = sum(a * b for a, b in zip(row, states[k], strict=True))
                forced = sum(v * value["G"][name][i] for name, v in u.items())
                if not isclose(states[k + 1][i], free + forced, abs_tol=2e-11, rel_tol=2e-9):
                    return False
        return True
    except (KeyError, ValueError, TypeError, IndexError, ArithmeticError):
        return False
