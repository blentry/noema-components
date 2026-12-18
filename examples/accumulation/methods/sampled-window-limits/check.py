"""Independently scan the original rows in chronological order, without slicing."""

from json import dumps
from math import isfinite


def _text(item):
    return isinstance(item, str) and item.strip() == item and len(item) > 0


def _real(item):
    return type(item) is int or (type(item) is float and isfinite(item))


def _scan(rows, rule, columns):
    required = {"id", "state", "index", "unit", "start_step", "end_step"}
    if not required.issubset(rule) or set(rule) - required not in ({"min"}, {"max"}, {"min", "max"}):
        raise ValueError("Missing bound or invalid fields")
    if not all(_real(rule[k]) for k in ("min", "max") if k in rule):
        raise ValueError("Non-numeric bound")
    lower, upper = rule.get("min"), rule.get("max")
    if lower is not None and upper is not None and upper < lower:
        raise ValueError("Reversed bounds")
    index, unit = columns[rule["state"]]
    if type(rule["index"]) is not int or index != rule["index"] or unit != rule["unit"]:
        raise ValueError("Inconsistent coordinate")
    left, right = rule["start_step"], rule["end_step"]
    if type(left) is not int or type(right) is not int or left < 0 or right < left or right >= len(rows):
        raise ValueError("Unavailable steps")

    low = high = left
    violation = None
    for step in range(left, right + 1):
        sample = rows[step][index]
        if sample < rows[low][index]:
            low = step
        if sample > rows[high][index]:
            high = step
        in_range = (lower is None or lower <= sample) and (upper is None or sample <= upper)
        if not in_range and violation is None:
            violation = step
    return {**rule, "min_value": rows[low][index], "min_step": low,
            "max_value": rows[high][index], "max_step": high,
            "first_violation": violation, "verdict": "fail" if violation is not None else "pass"}


def check(inputs, parameters):
    try:
        trace, policy, report = inputs["trajectory"], inputs["policy"], inputs["report"]
        if set(policy) != {"state_names", "dt_s", "windows"} or trace["hold"] != "zoh":
            return False
        if not all(_real(p) and p > 0 for p in (trace["dt_s"], policy["dt_s"])):
            return False
        if trace["dt_s"] != policy["dt_s"] or not isinstance(trace["channel_units"], dict):
            return False
        if any(not (_text(k) and _text(v)) for k, v in trace["channel_units"].items()):
            return False
        names, units, rows = policy["state_names"], trace["state_units"], trace["states"]
        conditions, rules = trace["conditions"], policy["windows"]
        if not all(isinstance(v, list) for v in (names, units, rows, conditions, rules)):
            return False
        if not (names and rows and rules) or not all(map(_text, names + units + conditions)):
            return False
        if "state_names" in trace and names != trace["state_names"]:
            return False
        columns = {name: (i, units[i]) for i, name in enumerate(names)}
        if len(columns) != len(names) or len(columns) != len(units):
            return False
        for row in rows:
            if not isinstance(row, list) or len(row) != len(columns) or not all(map(_real, row)):
                return False
        ids = [rule["id"] for rule in rules]
        if not all(map(_text, ids)) or len(set(ids)) != len(rules):
            return False
        scanned = [_scan(rows, rule, columns) for rule in rules]
        expected = {
            "conditions": conditions, "physical_applicability": "unknown", "windows": scanned,
            "verdict": "pass" if all(w["first_violation"] is None for w in scanned) else "fail",
        }
        # Python equality alone would accept false as step 0 and true as step 1.
        return dumps(expected, sort_keys=True, allow_nan=False) == dumps(report, sort_keys=True, allow_nan=False)
    except (KeyError, IndexError, TypeError, ValueError):
        return False
