"""Prepare a ZOH test bench once. Evaluate a matrix law or an init/step program."""

from copy import deepcopy
from math import isfinite
from numbers import Real
from pathlib import Path
from runpy import run_path

import numpy as np

transition = run_path(str(Path(__file__).resolve().parents[1] / "held-linear-transition/resources/transition.py"))["transition"]


def matrices(law):
    a, b, c, d = (np.asarray(law[key], float) for key in ("A", "B", "C", "D"))
    n = len(c)
    if not n or a.shape != (n, n) or b.shape != (n, 2) or c.shape != (n,) or d.shape != (2,):
        raise ValueError("Use a two-input, one-output sampled controller")
    return a, b, c, d


def realization(law):
    a, b, c, d = matrices(law)

    def init():
        return np.zeros(len(c))

    def step(z, time_s, reference, measured_position):
        signal = np.array([reference, measured_position])
        raw = c @ z + d @ signal
        next_state = a @ z + b @ signal
        if not np.isfinite(np.r_[next_state, raw]).all():
            raise ValueError("Nonfinite controller")
        return next_state, float(np.clip(raw, -law["limit"], law["limit"]))

    return init, step


def prepare(case, steps, dt):
    """Build one plant transition, including both held input columns."""
    plant = case["plant"]
    f, g, e, h, t = (np.asarray(plant[k], float) for k in ("A", "b", "e", "sense", "load"))
    n = len(plant["state_units"])
    if not n or f.shape != (n, n) or any(v.shape != (n,) for v in (g, e, h, t)):
        raise ValueError("State and port dimensions differ")
    start, stop, amplitude = case["pulse"]
    r = case["reference"]
    if not r or type(start) is not int or type(stop) is not int or not 0 <= start <= stop <= steps:
        raise ValueError("Use a nonzero reference and a half-open pulse within the horizon")
    model = transition({
        "A": plant["A"], "state_units": plant["state_units"], "dt_s": dt, "hold": "zoh",
        "channels": [
            {"name": "command", "unit": plant["command_unit"], "column": plant["b"]},
            {"name": "disturbance", "unit": plant["command_unit"], "column": plant["e"]},
        ],
        "conditions": ["Disturbance is held separately and is hidden from the controller."],
    })
    F = np.array(model["F"])
    G = np.column_stack((model["G"]["command"], model["G"]["disturbance"]))

    def replay(init, step):
        x, z = np.zeros(n), init()
        command, load = [], [0.0]
        for tick in range(steps):
            z, u = step(z, tick * dt, r, float(h @ x))
            if isinstance(u, bool) or not isinstance(u, Real) or not isfinite(u):
                raise ValueError("Expected a finite scalar command")
            # A program owns its actuator limit. Preserve violations in the trace.
            u = float(u)
            x = F @ x + G @ [u, amplitude if start <= tick < stop else 0.0]
            if not np.isfinite(x).all():
                raise ValueError("Nonfinite simulation")
            load.append(float(t @ x))
            command.append(u)
        return {"load": load, "command": command}

    return replay


def score(trace, case, req):
    deviation = np.asarray(trace["load"]) / case["reference"] - 1
    outside = np.flatnonzero(abs(deviation) > 0.02)
    first = int(outside[-1] + 1)
    tail = int(np.floor(0.2 / req["dt_s"] + 1e-10)) + 1
    metrics = {
        "overshoot_fraction": max(0.0, float(deviation.max())),
        "settling_s": first * req["dt_s"] if first < len(deviation) else None,
        "steady_fraction": float(abs(deviation[-tail:]).max()),
        "peak_command": max(map(abs, trace["command"])),
    }
    bounds = {**req["limits"], "peak_command": req["limit"]}
    metrics["passed"] = all(
        value is not None and value <= bounds[k] for k, value in metrics.items()
    )
    return metrics


def bench(request):
    """Return evaluate(init, step) for one fixed set of cases, timing and bounds."""
    req = deepcopy(request)
    steps, dt = req["steps"], req["dt_s"]
    if (
        not isfinite(dt)
        or dt <= 0
        or steps * dt < 0.2
        or type(steps) is not int
        or not isfinite(req["limit"])
        or req["limit"] <= 0
        or not req["cases"]
    ):
        raise ValueError("Check sample period, bounds, scenarios and 0.2 s scoring window")
    plants = {}
    units = set()
    for case in req["cases"]:
        name = case["id"]
        units.add((case["plant"]["position_unit"], case["plant"]["command_unit"]))
        if name in plants or len(units) != 1:
            raise ValueError("Use distinct case IDs and one position/command unit pair")
        plants[name] = case, prepare(case, steps, dt)

    def evaluate(init, step):
        traces = {name: replay(init, step) for name, (_, replay) in plants.items()}
        metrics = {name: score(traces[name], case, req) for name, (case, _) in plants.items()}
        verdict = "pass" if all(item["passed"] for item in metrics.values()) else "fail"
        return {
            "metrics": metrics,
            "traces": traces,
            "decision": {"verdict": verdict, "basis": "one fixed controller on all listed cases"},
        }

    return evaluate


def run(inputs, parameters):
    req, law = inputs["request"], inputs["controller"]
    if law["dt_s"] != req["dt_s"] or not 0 < law["limit"] <= req["limit"]:
        raise ValueError("Incompatible controller period or command bound")
    return {"result": bench(req)(*realization(law))}
