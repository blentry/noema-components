"""Check ZOH, both stabilizing Riccati certificates and every realized coefficient."""

from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp


def close(x, y):
    x, y = np.asarray(x), np.asarray(y)
    return x.shape == y.shape and bool(np.isfinite(x).all() and np.allclose(x, y, rtol=1e-8, atol=2e-9))


def riccati(f, g, p, q):
    k = g @ p @ f / (1 + g @ p @ g)
    m = f - np.outer(g, k)
    if (
        not close(p, p.T) or np.min(np.linalg.eigvalsh(p)) < -1e-8
        or np.max(abs(np.linalg.eigvals(m))) >= 1.0
        or not close(p, m.T @ p @ m + np.diag(q) + np.outer(k, k))
    ):
        raise ValueError("Bad Riccati certificate")
    return k


def check(outputs, parameters):
    try:
        req = parameters["inputs"]["request"]
        model = req["nominal"]
        result = outputs["result"]
        proof = result["certificate"]
        n = len(model["b"])
        h, t = np.array(model["sense"]), np.array(model["load"])
        if (req["dt_s"] <= 0 or req["limit"] <= 0 or len(model["state_units"]) != n
                or any(len(req[name]) != n or min(req[name]) < 0 or max(req[name]) <= 0 for name in ("q", "w"))):
            return False
        # Integrate all initial-state basis vectors and the forced response together.
        a, b = np.array(model["A"]), np.array(model["b"])

        def rate(t, x):
            dx = a @ x.reshape(n, n + 1)
            dx[:, n] += b
            return dx.ravel()

        result_ivp = solve_ivp(rate, (0, req["dt_s"]), np.eye(n, n + 1).ravel(),
                               method="DOP853", rtol=1e-12, atol=1e-13)
        if not result_ivp.success:
            return False
        zoh = result_ivp.y[:, -1].reshape(n, n + 1)
        f, g = zoh[:, :n], zoh[:, n]
        k = riccati(f, g, np.array(proof["P"]), req["q"])
        dual = riccati(f.T, h, np.array(proof["S"]), req["w"])
        correction = np.array(proof["L"])
        fixed = np.array(proof["equilibrium"])
        if not all((close(f, proof["F"]), close(g, proof["G"]), close(k, proof["K"]),
                    close(f @ correction, dual), close(t @ fixed[:-1], 1.0),
                    close(f @ fixed[:-1] + g * fixed[-1], fixed[:-1]))):
            return False
        law = result["controller"]
        if (set(law) != {"dt_s", "limit", "A", "B", "C", "D"}
                or any(req[name] != law[name] for name in ("dt_s", "limit"))):
            return False
        # A basis of the augmented input determines the entire linear recursion.
        for basis in np.eye(n + 2):
            x, r, measurement = basis[:n], *basis[n:]
            est = x + correction * (measurement - h @ x)
            u = fixed[-1] * r - k @ (est - fixed[:-1] * r)
            if not close(law["C"] @ x + law["D"] @ basis[n:], u):
                return False
            if not close(law["A"] @ x + law["B"] @ basis[n:], f @ est + g * u):
                return False
        template = Path(__file__).with_name("controller.py").read_text()
        program = template.replace("LAW = None", "LAW = " + json.dumps(law, sort_keys=True, allow_nan=False))
        return result["program"] == program and result["sha256"] == sha256(program.encode()).hexdigest()
    except (KeyError, TypeError, ValueError, IndexError, np.linalg.LinAlgError):
        return False
