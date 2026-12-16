"""Choose a sample period from a finite list using only the delivered files."""

from hashlib import sha256
from importlib.metadata import version
import json
from math import expm1, isclose
from pathlib import Path
from runpy import run_path
import sys


def trial(model, settings, transition, check):
    h = model["dt_s"]

    def ticks(t):
        n = round(t / h)
        if not isclose(n * h, t, rel_tol=0, abs_tol=1e-12):
            raise ValueError("The pulse and score boundaries must be sample times")
        return n

    value = transition(model)
    if not check({"result": value}, {"inputs": {"request": model}}):
        raise ValueError("Transition disagrees with independent integration")
    start, end, torque = settings["pulse"]
    first, stop = ticks(start), ticks(end)
    f, g = value["F"], value["G"]
    target = settings["target_rad_s"]
    samples, states = [], [[0.0, 0.0]]
    # Check the complete trajectory against the rotor's continuous closed form.
    angle = speed = 0.0
    k = -expm1(-h)
    for i in range(ticks(settings["duration_s"])):
        p, v = states[-1]
        current = (target + settings["gain"] * (target - v)) / 2
        load = torque if first <= i < stop else 0.0
        samples.append({"current": current, "load": load})
        state = [
            row[0] * p + row[1] * v + g["current"][j] * current + g["load"][j] * load
            for j, row in enumerate(f)
        ]
        rate = 2 * current - load
        angle += k * speed + (h - k) * rate
        speed += k * (rate - speed)
        if not all(isclose(a, b, abs_tol=2e-11, rel_tol=2e-9)
                   for a, b in zip((angle, speed), state, strict=True)):
            raise ValueError("Different rotor trajectory")
        states.append(state)
    peak = max(abs(v) for p, v in states)
    error = max(abs(v - target) for p, v in states[ticks(settings["error_start_s"]):])
    return {
        "model": model, "transition": value, "samples": samples, "states": states,
        "peak_rad_s": peak, "error_rad_s": error,
        "passed": peak <= settings["max_speed_rad_s"] and error <= settings["max_error_rad_s"],
    }


def screen(directory, problem):
    manifest = json.loads((directory / "manifest.json").read_bytes())
    for name, digest in manifest["files"].items():
        if "sha256:" + sha256((directory / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Changed delivery file {name}")
    env = manifest["environment"]
    if sys.version.split()[0] != env["python"] or any(version(k) != v for k, v in env["packages"].items()):
        raise ValueError("Different numerical environment")
    source = manifest["entry"]
    checker = "held-linear-transition/check.py"
    transition = run_path(str(directory / source))[manifest["function"]]
    check = run_path(str(directory / checker))["check"]
    settings = problem["screen"]
    trials = [
        trial({**problem["model"], "dt_s": h}, settings, transition, check)
        for h in settings["periods_s"]
    ]
    return {
        "source": manifest["files"][source], "checker": manifest["files"][checker],
        "attempts": len(trials), "trials": trials,
        "selected": max(t["model"]["dt_s"] for t in trials if t["passed"]),
    }


if __name__ == "__main__":
    problem = json.loads(Path(sys.argv[2]).read_bytes())
    print(json.dumps(screen(Path(sys.argv[1]), problem), allow_nan=False))
