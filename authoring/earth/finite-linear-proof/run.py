"""Check an affine minimization witness using rational arithmetic, without SciPy."""

import sys
from math import ceil
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "finite-linear-solve"))
from linear_model import number, rational, validate


def _dot(terms, point):
    return sum(rational(c) * point[x] for x, c in terms.items())


def _evaluate(model, point):
    variables = model["variables"]
    if not isinstance(point, dict) or point.keys() != variables.keys():
        raise ValueError("Every variable must be assigned exactly once")
    point = {x: rational(v) for x, v in point.items()}
    violations = []
    for x, v in variables.items():
        if not rational(v["lower"]) <= point[x] <= rational(v["upper"]) or (
            v["domain"] == "integer" and point[x].denominator != 1
        ):
            violations.append("domain:" + x)
    for name, row in model["constraints"].items():
        residual = _dot(row["terms"], point) - rational(row["rhs"])
        if not {"=": residual == 0, "<=": residual <= 0, ">=": residual >= 0}[
            row["sense"]
        ]:
            violations.append("row:" + name)
    obj = model["objective"]
    return sorted(violations), rational(obj["offset"]) + _dot(obj["terms"], point)


def _bound(model, dual):
    rows = model["constraints"]
    if not isinstance(dual, dict) or dual.keys() != rows.keys():
        return None
    obj = model["objective"]
    bound = rational(obj["offset"])
    reduced = {x: rational(obj["terms"].get(x, 0)) for x in model["variables"]}
    for name, row in rows.items():
        y = rational(dual[name])
        if (row["sense"] == "<=" and y > 0) or (row["sense"] == ">=" and y < 0):
            return None
        bound += y * rational(row["rhs"])
        for x, a in row["terms"].items():
            reduced[x] -= y * rational(a)
    # The residual affine form is minimized over the full continuous box.
    for x, v in model["variables"].items():
        bound += reduced[x] * rational(v["lower" if reduced[x] >= 0 else "upper"])
    return bound


def _integer_cost(model):
    obj = model["objective"]
    constant = rational(obj["offset"])
    for x, c in obj["terms"].items():
        v = model["variables"][x]
        if rational(v["lower"]) == rational(v["upper"]):
            constant += rational(c) * rational(v["lower"])
        elif rational(c) and (v["domain"] != "integer" or rational(c).denominator != 1):
            return False
    return constant.denominator == 1


def run(inputs, parameters):
    model, candidate = inputs["request"], inputs["candidate"]
    validate(model)
    if not isinstance(candidate, dict) or not candidate.keys() <= {
        "point",
        "cost",
        "dual",
        "alternative",
    }:
        raise ValueError("Unexpected candidate fields")
    integral = _integer_cost(model)
    dual = candidate.get("dual")
    bound = _bound(model, dual) if dual is not None else None
    decision = {
        "unit": model["objective"]["unit"],
        "feasible": {"verdict": "unknown"},
        "cost": {"verdict": "unknown"},
        "integer_cost": {"verdict": "pass" if integral else "unknown"},
        "lower_bound": {"verdict": "unknown" if dual is None else "fail"},
        "optimal": {"verdict": "unknown"},
    }
    if bound is not None:
        decision["lower_bound"] = {"verdict": "pass", "value": number(bound)}
    if candidate.get("point") is None:
        return {"result": decision}
    violations, cost = _evaluate(model, candidate["point"])
    decision["feasible"] = {
        "verdict": "fail" if violations else "pass",
        "violations": violations,
    }
    decision["cost"]["value"] = number(cost)
    if candidate.get("cost") is not None:
        decision["cost"]["verdict"] = (
            "pass" if rational(candidate["cost"]) == cost else "fail"
        )
    if violations:
        decision["optimal"] = {"verdict": "fail", "basis": "infeasible"}
    elif (
        bound is not None
        and cost == (ceil(bound) if integral else bound)
        and decision["cost"]["verdict"] == "pass"
    ):
        decision["optimal"] = {
            "verdict": "pass",
            "basis": "integer_ceiling" if cost != bound else "matching_bound",
            "bound": number(cost),
        }
    elif candidate.get("alternative") is not None:
        errors, other = _evaluate(model, candidate["alternative"])
        if not errors and other < cost:
            decision["optimal"] = {
                "verdict": "fail",
                "basis": "cheaper_witness",
                "cost": number(other),
            }
    return {"result": decision}
