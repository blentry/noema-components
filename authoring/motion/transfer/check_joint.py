"""Whole-call check by direct integration with no access to the discrete coefficients."""

from math import isclose, sumprod


def integrate(model, x, sample):
    h = model["dt_s"] / 32
    inputs = [sample[ch["name"]] for ch in model["channels"]]
    offsets = [sumprod(inputs, col) for col in zip(*(c["column"] for c in model["channels"]), strict=True)]

    def rate(y):
        return [sumprod(row, y) + b for row, b in zip(model["A"], offsets, strict=True)]

    def add(k, weight):
        return [a + h * b * weight for a, b in zip(x, k, strict=True)]

    for _ in range(32):
        a = rate(x)
        b = rate(add(a, 0.5))
        c = rate(add(b, 0.5))
        d = rate(add(c, 1))
        x = add([i + 2 * j + 2 * k + m for i, j, k, m in zip(a, b, c, d, strict=True)], 1 / 6)
    return x


def check(outputs, parameters):
    try:
        model, sequence, result = (outputs[key] for key in ("request", "sequence", "trajectory"))
        states = result["states"]
        x = sequence["initial"]
        units = {c["name"]: c["unit"] for c in model["channels"]}
        if (
            result["conditions"] != model["conditions"] or result["channel_units"] != units
            or sequence["channel_units"] != units or x != states[0] or model["hold"] != "zoh"
            or any(result[k] != model[k] or sequence[k] != model[k] for k in ("hold", "dt_s", "state_units"))
            or not sequence["samples"] or len(sequence["samples"]) + 1 != len(states)
        ):
            return False
        for sample, state in zip(sequence["samples"], states[1:], strict=True):
            if sample.keys() != units.keys():
                return False
            x = integrate(model, x, sample)
            if any(not isclose(a, b, abs_tol=2e-9, rel_tol=2e-8) for a, b in zip(x, state, strict=True)):
                return False
        return True
    except (KeyError, ValueError, TypeError, IndexError, ArithmeticError):
        return False
