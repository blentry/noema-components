"""Produce (not certify) an incumbent and relaxation multipliers with HiGHS."""

from fractions import Fraction

from linear_model import number, rational, validate
from scipy.optimize import linprog


def _recover(x):
    # A rational reconstruction is a conjecture. The proof component checks it exactly.
    return Fraction(float(x)).limit_denominator(1_000_000)


def run(inputs, parameters):
    model = inputs["request"]
    validate(model)
    variables = model["variables"]
    names = sorted(variables)
    costs = model["objective"]
    integer = [int(variables[x]["domain"] == "integer") for x in names]

    def vector(expr, sign=1):
        return [sign * float(rational(expr["terms"].get(x, 0))) for x in names]

    eq, ub = [], []
    for name, row in sorted(model["constraints"].items()):
        sign = -1 if row["sense"] == ">=" else 1
        group = eq if row["sense"] == "=" else ub
        group.append(
            (name, sign, vector(row, sign), sign * float(rational(row["rhs"])))
        )
    options = {
        "c": vector(costs),
        "bounds": [
            [float(rational(variables[x][k])) for k in ("lower", "upper")]
            for x in names
        ],
        "method": "highs",
    }
    for tag, group in (("eq", eq), ("ub", ub)):
        if group:
            options["A_" + tag] = [r[2] for r in group]
            options["b_" + tag] = [r[3] for r in group]
    lp = linprog(**options)
    answer = linprog(**options, integrality=integer) if any(integer) else lp
    dual = point = cost = None
    if lp.success:
        dual = {
            row[0]: number(row[1] * _recover(price))
            for rows, margins in ((eq, lp.eqlin.marginals), (ub, lp.ineqlin.marginals))
            for row, price in zip(rows, margins, strict=True)
        }
    if answer.success:
        values = {x: _recover(v) for x, v in zip(names, answer.x, strict=True)}
        point = {x: number(v) for x, v in values.items()}
        cost = number(
            rational(costs["offset"])
            + sum(rational(c) * values[x] for x, c in costs["terms"].items())
        )
    return {"result": {"point": point, "cost": cost, "dual": dual}}
