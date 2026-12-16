"""Propagate a given sequence using named, piecewise-constant inputs."""

from copy import deepcopy
from math import fsum, isfinite, sumprod


def run(inputs, parameters):
    report, sequence = inputs["report"], inputs["sequence"]
    value = report["value"]
    metadata = {key: value[key] for key in ("state_units", "channel_units", "hold", "dt_s")}
    if (
        set(sequence) != {*metadata, "initial", "samples"}
        or any(sequence[key] != expected for key, expected in metadata.items())
        or metadata["hold"] != "zoh" or not sequence["samples"]
        or set(value["G"]) != metadata["channel_units"].keys()
    ):
        raise ValueError("Sequence and model must agree on channels, units, hold and sample period")
    n = len(value["state_units"])
    x = sequence["initial"]
    if len(x) != n or not all(type(v) in (int, float) and isfinite(v) for v in x):
        raise ValueError("Supply one finite initial value per state")
    states = [x.copy()]
    for u in sequence["samples"]:
        if u.keys() != value["G"].keys() or not all(type(v) in (int, float) and isfinite(v) for v in u.values()):
            raise ValueError("Supply one finite value per named input at every tick")
        x = [
            sumprod(row, x) + fsum(column[i] * u[name] for name, column in value["G"].items())
            for i, row in enumerate(value["F"])
        ]
        if len(x) != n or not all(map(isfinite, x)):
            raise ValueError("Invalid propagated state")
        states.append(x)
    return {"trajectory": {**deepcopy(metadata), "conditions": value["conditions"].copy(), "states": states}}
