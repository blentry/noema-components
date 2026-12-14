"""Validate the solver handoff; do not infer feasibility or optimality here."""

from fractions import Fraction


def check(outputs, parameters):
    try:
        model, candidate = outputs["request"], outputs["result"]
        if candidate.keys() != {"point", "cost", "dual"}:
            return False
        dual = candidate["dual"]
        if dual is not None:
            if dual.keys() != model["constraints"].keys():
                return False
            for price in dual.values():
                Fraction(str(price))
        point = candidate["point"]
        if point is None:
            return candidate["cost"] is None
        if point.keys() != model["variables"].keys():
            return False
        objective = model["objective"]
        total = Fraction(str(objective["offset"]))
        for x, value in point.items():
            total += Fraction(str(value)) * Fraction(str(objective["terms"].get(x, 0)))
        return total == Fraction(str(candidate["cost"]))
    except (ArithmeticError, AttributeError, KeyError, TypeError, ValueError):
        return False
