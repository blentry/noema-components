"""Shared, dependency-free syntax for bounded affine minimization."""

from fractions import Fraction


def rational(x):
    if type(x) not in (int, float, str):
        raise ValueError("Expected an integer, finite decimal or rational string")
    try:
        return Fraction(str(x))
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError("Expected a finite rational number") from exc


def number(q):
    return int(q) if q.denominator == 1 else str(q)


def variable(lower, upper, unit, domain="continuous"):
    return {"lower": lower, "upper": upper, "unit": unit, "domain": domain}


def row(terms, sense, rhs, unit):
    return {"terms": terms, "sense": sense, "rhs": rhs, "unit": unit}


def program(variables, constraints, terms, *, unit, offset=0):
    model = {
        "variables": variables,
        "constraints": constraints,
        "objective": {"terms": terms, "offset": offset, "unit": unit},
    }
    validate(model)
    return model


def _name(s):
    return isinstance(s, str) and bool(s.strip())


def _fields(item, *fields):
    if not isinstance(item, dict) or item.keys() != set(fields):
        raise ValueError(f"Expected exactly {fields}")
    if "unit" in fields and not _name(item["unit"]):
        raise ValueError("Expected a non-empty unit")


def validate(model):
    _fields(model, "variables", "constraints", "objective")
    variables, constraints, objective = (
        model[k] for k in ("variables", "constraints", "objective")
    )
    if not variables or not all(
        isinstance(d, dict) and all(map(_name, d)) for d in (variables, constraints)
    ):
        raise ValueError("Expected named variables and constraints")
    for v in variables.values():
        _fields(v, "lower", "upper", "domain", "unit")
        if v["domain"] not in ("integer", "continuous") or rational(
            v["lower"]
        ) > rational(v["upper"]):
            raise ValueError("Invalid decision domain or bounds")
    _fields(objective, "terms", "unit", "offset")
    rational(objective["offset"])
    for constraint in constraints.values():
        _fields(constraint, "terms", "sense", "rhs", "unit")
        if constraint["sense"] not in ("<=", "=", ">="):
            raise ValueError("Expected <=, = or >=")
        rational(constraint["rhs"])
    for expression in (*constraints.values(), objective):
        terms = expression["terms"]
        if not isinstance(terms, dict) or not terms.keys() <= variables.keys():
            raise ValueError("Unexpected variable in linear expression")
        for value in terms.values():
            rational(value)
