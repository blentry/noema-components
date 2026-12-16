"""Discrete output feedback with a constant-reference equilibrium map."""

from hashlib import sha256
import json
from pathlib import Path
from runpy import run_path

import numpy as np
from scipy.linalg import solve_discrete_are

transition = run_path(str(Path(__file__).resolve().parents[1] / "held-linear-transition/resources/transition.py"))["transition"]


def design(request):
    model = request["nominal"]
    a, b, h, t = (np.asarray(model[k], float) for k in ("A", "b", "sense", "load"))
    dt, limit = request["dt_s"], request["limit"]
    n = b.size
    q, w = (np.asarray(request[k], float) for k in ("q", "w"))
    if (
        not n or a.shape != (n, n)
        or any(x.shape != (n,) for x in (b, h, t, q, w))
        or len(model["state_units"]) != n
        or dt <= 0 or limit <= 0 or np.any(q < 0) or np.any(w < 0)
        or not np.any(q) or not np.any(w)
    ):
        raise ValueError("Invalid dimensions, time, command bound or diagonal weights")
    step = transition({
        "A": model["A"], "state_units": model["state_units"], "dt_s": dt, "hold": "zoh",
        "channels": [{"name": "command", "unit": model["command_unit"], "column": model["b"]}],
        "conditions": ["Nominal model with no external disturbance."],
    })
    f, g = np.array(step["F"]), np.array(step["G"]["command"])
    p = solve_discrete_are(f, g[:, None], np.diag(q), 1.0)
    k = g @ p @ f / (1.0 + g @ p @ g)
    s = solve_discrete_are(f.T, h[:, None], np.diag(w), 1.0)
    l_gain = s @ h / (1.0 + h @ s @ h)
    # For unit reference solve x = Fx + Gu, load*x = 1, then u = Nr - Kx.
    dc = np.block([[np.eye(n) - f, -g[:, None]], [t[None, :], np.zeros((1, 1))]])
    fixed = np.linalg.solve(dc, np.r_[np.zeros(n), 1.0])
    feed = fixed[-1] + k @ fixed[:-1]
    update = np.eye(n) - np.outer(l_gain, h)
    closed = f - np.outer(g, k)
    if any(np.max(abs(np.linalg.eigvals(x))) >= 1 for x in (closed, f @ update)):
        raise ValueError("Unstable nominal regulator or estimator")
    law = {
        "dt_s": dt, "limit": limit,
        "A": (closed @ update).tolist(),
        "B": np.column_stack((feed * g, closed @ l_gain)).tolist(),
        "C": (-k @ update).tolist(), "D": [float(feed), float(-k @ l_gain)],
    }
    # The plant sees limited effort. Prediction uses the linear pre-limit effort.
    template = Path(__file__).with_name("controller.py").read_text()
    source = template.replace("LAW = None", "LAW = " + json.dumps(law, sort_keys=True, allow_nan=False))
    return {
        "controller": law,
        "program": source,
        "sha256": sha256(source.encode()).hexdigest(),
        "certificate": {
            "F": f.tolist(), "G": g.tolist(), "K": k.tolist(), "L": l_gain.tolist(),
            "P": p.tolist(), "S": s.tolist(), "equilibrium": fixed.tolist(),
        },
    }


def run(inputs, parameters):
    return {"result": design(inputs["request"])}
