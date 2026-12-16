"""Audit the exact decisions by summing the supporting inequalities column by column."""

import json
from fractions import Fraction
from math import ceil
from operator import eq, ge, le


def q(x):
    return Fraction(str(x))


def encode(value):
    return int(value) if value.denominator == 1 else str(value)


def check(outputs, parameters):
    try:
        m, w, result = outputs["request"], outputs["candidate"], outputs["result"]
        obj, rows, box = m["objective"], m["constraints"], m["variables"]
        offset = q(obj["offset"])
        coefficients = {x: q(obj["terms"].get(x, 0)) for x in box}
        free = {
            x
            for x, v in box.items()
            if q(v["lower"]) != q(v["upper"]) and coefficients[x]
        }
        constant = offset + sum(
            coefficients[x] * q(box[x]["lower"]) for x in box.keys() - free
        )
        integral = constant % 1 == 0 and all(
            box[x]["domain"] == "integer" and coefficients[x] % 1 == 0 for x in free
        )
        decision = {
            "unit": obj["unit"],
            "integer_cost": {"verdict": "pass" if integral else "unknown"},
            "feasible": {"verdict": "unknown"},
            "cost": {"verdict": "unknown"},
            "lower_bound": {"verdict": "unknown"},
            "optimal": {"verdict": "unknown"},
        }

        def evaluate(point):
            if point.keys() != box.keys():
                raise ValueError("Point has different variables")
            invalid = [
                "domain:" + x
                for x, v in box.items()
                if q(point[x]) < q(v["lower"])
                or q(point[x]) > q(v["upper"])
                or (v["domain"] == "integer" and q(point[x]) % 1)
            ]
            for key, row in rows.items():
                lhs = sum(q(a) * q(point[x]) for x, a in row["terms"].items())
                if not {"<=": le, "=": eq, ">=": ge}[row["sense"]](lhs, q(row["rhs"])):
                    invalid.append("row:" + key)
            return sorted(invalid), offset + sum(
                q(point[x]) * coefficients[x] for x in box
            )

        y, lower = w.get("dual"), None
        if y is not None:
            decision["lower_bound"] = {"verdict": "fail"}
            if (
                isinstance(y, dict)
                and y.keys() == rows.keys()
                and all(
                    q(y[i]) * {"=": 0, "<=": -1, ">=": 1}[row["sense"]] >= 0
                    for i, row in rows.items()
                )
            ):
                lower = offset + sum(q(y[i]) * q(r["rhs"]) for i, r in rows.items())
                for x, v in box.items():
                    gap = coefficients[x] - sum(
                        q(y[i]) * q(r["terms"].get(x, 0)) for i, r in rows.items()
                    )
                    lower += min(q(v["lower"]) * gap, q(v["upper"]) * gap)
                decision["lower_bound"] = {"verdict": "pass", "value": encode(lower)}
        if w.get("point") is not None:
            errors, value = evaluate(w["point"])
            decision["feasible"] = {
                "verdict": "fail" if errors else "pass",
                "violations": errors,
            }
            cost = decision["cost"]
            cost["value"] = encode(value)
            if w.get("cost") is not None:
                cost["verdict"] = "pass" if q(w["cost"]) == value else "fail"
            if errors:
                decision["optimal"] = {"verdict": "fail", "basis": "infeasible"}
            elif (
                lower is not None
                and cost["verdict"] == "pass"
                and (lower == value or (integral and ceil(lower) == value))
            ):
                decision["optimal"] = {
                    "verdict": "pass",
                    "bound": encode(value),
                    "basis": "matching_bound" if value == lower else "integer_ceiling",
                }
            elif w.get("alternative") is not None:
                violations, alternative = evaluate(w["alternative"])
                if not violations and alternative < value:
                    decision["optimal"] = {
                        "verdict": "fail",
                        "basis": "cheaper_witness",
                        "cost": encode(alternative),
                    }
        return json.dumps(result, sort_keys=True) == json.dumps(
            decision, sort_keys=True
        )
    except (ArithmeticError, AttributeError, KeyError, TypeError, ValueError):
        return False
