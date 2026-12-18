"""Evaluate closed, zero-based limits on an already sampled state history."""

from math import isfinite


def _number(value):
    return type(value) is int or (type(value) is float and isfinite(value))


def _label(value):
    return isinstance(value, str) and bool(value) and value == value.strip()


def _validate(trajectory, policy):
    if not isinstance(trajectory, dict) or trajectory.get("hold") != "zoh":
        raise ValueError("hold")
    channels = trajectory.get("channel_units")
    if not isinstance(channels, dict) or not all(_label(k) and _label(v) for k, v in channels.items()):
        raise ValueError("channel_units")
    if not isinstance(policy, dict) or policy.keys() != {"state_names", "dt_s", "windows"}:
        raise ValueError("policy")
    period = trajectory.get("dt_s")
    if not _number(period) or period <= 0 or not _number(policy["dt_s"]) or policy["dt_s"] != period:
        raise ValueError("dt_s")
    names = policy["state_names"]
    if (not isinstance(names, list) or not names or not all(map(_label, names))
            or len(set(names)) != len(names) or trajectory.get("state_names", names) != names):
        raise ValueError("state_names")
    units = trajectory.get("state_units")
    if not isinstance(units, list) or len(units) != len(names) or not all(map(_label, units)):
        raise ValueError("state_units")
    states = trajectory.get("states")
    if not isinstance(states, list) or not states or any(
        not isinstance(row, list) or len(row) != len(names) or not all(map(_number, row))
        for row in states
    ):
        raise ValueError("states")
    if not isinstance(policy["windows"], list) or not policy["windows"]:
        raise ValueError("windows")
    seen = set()
    fields = {"id", "state", "index", "unit", "start_step", "end_step"}
    for window in policy["windows"]:
        if not isinstance(window, dict) or not fields <= window.keys() <= fields | {"min", "max"}:
            raise ValueError("window_fields")
        if not _label(window["id"]) or window["id"] in seen:
            raise ValueError("window_id")
        seen.add(window["id"])
        index = window["index"]
        if type(index) is not int or not 0 <= index < len(names) or names[index] != window["state"]:
            raise ValueError("state_index")
        if units[index] != window["unit"]:
            raise ValueError("unit")
        start, end = window["start_step"], window["end_step"]
        if type(start) is not int or type(end) is not int or not 0 <= start <= end < len(states):
            raise ValueError("step_range")
        bounds = window.keys() & {"min", "max"}
        if not bounds or not all(_number(window[key]) for key in bounds):
            raise ValueError("bounds")
        if len(bounds) == 2 and window["min"] > window["max"]:
            raise ValueError("bounds")


def _evaluate(states, window):
    start = window["start_step"]
    values = [row[window["index"]] for row in states[start:window["end_step"] + 1]]
    low, high = min(values), max(values)
    first = next((step for step, value in enumerate(values, start)
                  if ("min" in window and value < window["min"])
                  or ("max" in window and value > window["max"])), None)
    return {
        **window,
        "min_value": low, "min_step": start + values.index(low),
        "max_value": high, "max_step": start + values.index(high),
        "first_violation": first,
        "verdict": "pass" if first is None else "fail",
    }


def run(inputs, parameters):
    report = {"verdict": "unknown", "windows": [], "conditions": [], "physical_applicability": "unknown"}
    try:
        if not isinstance(inputs, dict):
            raise ValueError("inputs")
        trajectory, policy = inputs.get("trajectory"), inputs.get("policy")
        conditions = trajectory.get("conditions") if isinstance(trajectory, dict) else None
        if not isinstance(conditions, list) or not all(map(_label, conditions)):
            raise ValueError("conditions")
        report["conditions"] = conditions.copy()
        _validate(trajectory, policy)
    except ValueError as exc:
        report["reason"] = str(exc)
    else:
        rows = [_evaluate(trajectory["states"], w) for w in policy["windows"]]
        report["windows"] = rows
        report["verdict"] = "fail" if any(r["verdict"] == "fail" for r in rows) else "pass"
    return {"report": report}
