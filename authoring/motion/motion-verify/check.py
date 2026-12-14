"""Independent standard-library verification of samples, scores and the verdict."""

from math import isclose, isfinite, sumprod
from numbers import Real


def propagate(plant, dt):
    # Integrate each basis of (state, held control, held disturbance) by RK4.
    # The resulting linear transition is independent of SciPy's exponential.
    a, b, e = (plant[key] for key in ("A", "b", "e"))
    n = len(b)
    if n != len(plant["state_units"]) or n != len(a) or n != len(e) or not n:
        raise ValueError("Plant dimension")
    h = dt / 32

    def add(x, dx, scale):
        return [v + scale * d for v, d in zip(x, dx, strict=True)]

    def column(j):
        x = [float(i == j) for i in range(n)]
        offset = b if j == n else e if j == n + 1 else [0.0] * n

        def rate(state):
            return [sumprod(row, state) + u for row, u in zip(a, offset, strict=True)]

        for _ in range(32):
            k1 = rate(x)
            k2 = rate(add(x, k1, h / 2))
            k3 = rate(add(x, k2, h / 2))
            k4 = rate(add(x, k3, h))
            x = add(x, [p + 2 * (q + r) + s for p, q, r, s in zip(k1, k2, k3, k4)], h / 6)
        return x

    return list(zip(*(column(j) for j in range(n + 2)), strict=True))


def reference(case, request, init, step):
    plant = case["plant"]
    dt, ticks = request["dt_s"], request["steps"]
    transition = propagate(plant, dt)
    x, state = [0.0] * len(transition), init()
    load, command = [0.0], []
    start, end, disturbance = case["pulse"]
    if type(start) is not int or type(end) is not int or not 0 <= start <= end <= ticks:
        raise ValueError("Pulse outside horizon")
    target = case["reference"]
    for i in range(ticks):
        state, u = step(state, dt * i, target, sumprod(plant["sense"], x))
        if isinstance(u, bool) or not isinstance(u, Real) or not isfinite(u):
            raise ValueError("Invalid applied command")
        u = float(u)
        values = x + [u, disturbance if start <= i < end else 0.0]
        x = [sumprod(row, values) for row in transition]
        load.append(sumprod(plant["load"], x))
        command.append(u)
    if not all(isfinite(x) for x in load + command):
        raise ValueError("Nonfinite trace")
    errors = [y / target - 1 for y in load]
    settling = 0.0
    overshoot, steady = 0.0, 0.0
    for i, error in enumerate(errors):
        overshoot = max(overshoot, error)
        if abs(error) > 0.02:
            settling = (i + 1) * dt if i < ticks else None
        if (ticks - i) * dt <= 0.2 + 1e-13:
            steady = max(steady, abs(error))
    peak = max(abs(u) for u in command)
    limits = request["limits"]
    passed = (
        settling is not None
        and settling <= limits["settling_s"]
        and overshoot <= limits["overshoot_fraction"]
        and steady <= limits["steady_fraction"]
        and peak <= request["limit"]
    )
    return {"load": load, "command": command}, {
        "overshoot_fraction": overshoot,
        "steady_fraction": steady,
        "settling_s": settling,
        "peak_command": peak,
        "passed": passed,
    }


def agrees(actual, expected):
    if type(expected) is dict:
        return (
            type(actual) is dict
            and actual.keys() == expected.keys()
            and all(agrees(actual[k], v) for k, v in expected.items())
        )
    if type(expected) is list:
        return (
            type(actual) is list
            and len(actual) == len(expected)
            and all(agrees(x, y) for x, y in zip(actual, expected))
        )
    if type(expected) in (float, int):
        return type(actual) in (float, int) and isclose(
            actual, expected, abs_tol=2e-9, rel_tol=2e-8
        )
    return actual == expected and type(actual) is type(expected)


def verify_program(req, init, step, result):
    """Verify the evidence, including a correct report of a failed performance test."""
    try:
        dt = req["dt_s"]
        if (
            not isfinite(dt)
            or dt <= 0
            or type(req["steps"]) is not int
            or req["steps"] * dt < 0.2
            or not isfinite(req["limit"])
            or req["limit"] <= 0
            or not req["cases"]
        ):
            return False
        traces, scores, units = {}, {}, set()
        for case in req["cases"]:
            key = case["id"]
            units.add((case["plant"]["position_unit"], case["plant"]["command_unit"]))
            if key in traces or len(units) != 1:
                return False
            traces[key], scores[key] = reference(case, req, init, step)
        status = "pass" if all(s["passed"] for s in scores.values()) else "fail"
        return agrees(
            result,
            {
                "metrics": scores,
                "traces": traces,
                "decision": {
                    "verdict": status,
                    "basis": "one fixed controller on all listed cases",
                },
            },
        )
    except (KeyError, ValueError, TypeError, ArithmeticError, IndexError):
        return False


def check(outputs, parameters):
    try:
        data = parameters["inputs"]
        req, law = data["request"], data["controller"]
        result = outputs["result"]
        if law["dt_s"] != req["dt_s"] or not 0 < law["limit"] <= req["limit"]:
            return False

        def init():
            return [0.0] * len(law["A"])

        def step(state, _, r, position):
            v = [*state, r, position]
            u = sumprod(law["C"] + law["D"], v)
            z = [sumprod(x + y, v) for x, y in zip(law["A"], law["B"], strict=True)]
            if not all(map(isfinite, [u] + z)):
                raise ValueError("Nonfinite controller")
            return z, min(law["limit"], max(-law["limit"], u))

        if any(
            max(map(abs, trace["command"])) > law["limit"] for trace in result["traces"].values()
        ):
            return False
        return verify_program(req, init, step, result)
    except (KeyError, ValueError, TypeError, ArithmeticError, IndexError):
        return False
