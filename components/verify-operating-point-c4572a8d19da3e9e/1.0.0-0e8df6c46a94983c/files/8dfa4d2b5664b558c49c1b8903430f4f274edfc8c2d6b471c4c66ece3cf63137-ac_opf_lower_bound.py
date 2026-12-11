"""Compute an exact rational voltage-Lagrangian bound for zero phase shifts."""

from fractions import Fraction


def positive_definite(matrix):
    """Exact LDLᵀ elimination, with the lower triangle stored in place."""
    n = len(matrix)
    for k in range(n):
        pivot = matrix[k][k]
        if pivot <= 0:
            return False
        for i in range(k + 1, n):
            factor = matrix[i][k] / pivot
            if factor:
                for j in range(k + 1, i + 1):
                    matrix[i][j] -= factor * matrix[j][k]
    return True


def generation_minimum(coefficients, pg_bounds, qg_bounds, price_p, price_q):
    a, b, c = coefficients
    b -= price_p
    pmin, pmax = pg_bounds
    p = min(max(-b / (2 * a), pmin), pmax) if a > 0 else (pmin if b >= 0 else pmax)
    return (a * p + b) * p + c + min(-price_q * q for q in qg_bounds)


def voltage_form(case, lambdas, upper, lower):
    size = len(case.bus)
    zero = Fraction(0)
    real_y = [[zero] * size for _ in range(size)]
    imag_y = [[zero] * size for _ in range(size)]
    index = {row[0]: i for i, row in enumerate(case.bus)}
    for i, row in enumerate(case.bus):
        real_y[i][i] = row[4] / case.base
        imag_y[i][i] = row[5] / case.base
    for row in case.branch:
        f, t, r, x, b, _, _, _, tap, _, online = row[:11]
        if not online:
            continue
        f, t = index[f], index[t]
        tap = tap or Fraction(1)
        denom = r * r + x * x
        g, h = r / denom, -x / denom
        real_y[f][f] += g / (tap * tap)
        real_y[t][t] += g
        real_y[f][t] -= g / tap
        real_y[t][f] -= g / tap
        imag_y[f][f] += (h + b / 2) / (tap * tap)
        imag_y[t][t] += h + b / 2
        imag_y[f][t] -= h / tap
        imag_y[t][f] -= h / tap

    real_m, imag_m = [], []
    for (p, q), real, imag in zip(lambdas, real_y, imag_y, strict=True):
        real_m.append([case.base * (p * g - q * h) for g, h in zip(real, imag)])
        imag_m.append([case.base * (p * h + q * g) for g, h in zip(real, imag)])
    real_h = [[(real_m[i][j] + real_m[j][i]) / 2 for j in range(size)] for i in range(size)]
    imag_h = [[(imag_m[i][j] - imag_m[j][i]) / 2 for j in range(size)] for i in range(size)]
    for i in range(size):
        real_h[i][i] += upper[i] - lower[i]
    return [
        *(real + [-h for h in imag] for real, imag in zip(real_h, imag_h)),
        *(imag + real for real, imag in zip(real_h, imag_h)),
    ]


def lower_bound(case, seeds):
    if any(row[9] for row in case.branch if row[10]):
        return {"status": "unavailable", "detail": "The exact bound supports zero phase shifts."}
    if any(row[0] < 0 for row in case.cost):
        return {"status": "unavailable", "detail": "The exact bound requires convex quadratic costs."}
    # Decimal strings fix the chosen multipliers as exact rational numbers.
    lambdas = [(Fraction(row[0]), Fraction(row[1])) for row in seeds]
    upper = [Fraction(row[2]) for row in seeds]
    lower = [Fraction(row[3]) for row in seeds]
    if len(seeds) != len(case.bus) or min(*upper, *lower) < 0:
        raise ValueError("Misaligned or negative voltage-bound multipliers")

    form = voltage_form(case, lambdas, upper, lower)
    for shift_text in ("0.00000001", "0.0000001", "0.000001"):
        shift = Fraction(shift_text)
        trial = [row.copy() for row in form]
        for i, row in enumerate(trial):
            row[i] += shift
        if positive_definite(trial):
            break
    else:
        return {"status": "unavailable", "detail": "Selected multipliers did not yield a positive definite shifted form."}

    index = {row[0]: i for i, row in enumerate(case.bus)}
    total = sum(
        p * row[2] + q * row[3] - (u + shift) * row[11] ** 2 + l * row[12] ** 2
        for row, (p, q), u, l in zip(case.bus, lambdas, upper, lower, strict=True)
    )
    total += sum(
        generation_minimum(coefficients, (row[9], row[8]), (row[4], row[3]), *lambdas[index[row[0]]])
        for row, coefficients in zip(case.gen, case.cost, strict=True) if row[7] > 0
    )
    scale = 10**10
    rounded_down = (total * scale).__floor__()
    whole, fraction = divmod(abs(rounded_down), scale)
    return {
        "status": "verified",
        "lower_bound_per_hour": f"{'-' if rounded_down < 0 else ''}{whole}.{fraction:010d}",
        "diagonal_shift": shift_text,
        "positive_pivots": len(form),
        "multipliers_in_input_bus_order": seeds,
        "method": (
            "Exact rational LDLᵀ of the real rectangular voltage form plus diagonal shift. "
            "Minimize the generator terms over their original boxes and use the voltage upper "
            "bounds for the shift. Thermal, angle and reference constraints are relaxed."
        ),
    }
