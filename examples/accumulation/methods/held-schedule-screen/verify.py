"""Audit the joins between checked trajectories, sampled reports and a finite comparison."""

from hashlib import sha256
from itertools import product
from json import dumps
from math import isfinite


def _need(ok):
    if not ok:
        raise ValueError("Inconsistent schedule evidence")


def _json(value):
    return dumps(value, sort_keys=True, allow_nan=False)


def _same(left, right):
    # Boolean witnesses must not compare equal to numeric 0 or 1.
    _need(_json(left) == _json(right))


def _real(value):
    return type(value) in (int, float) and isfinite(value)


def _text(value):
    return isinstance(value, str) and value and value.strip() == value


def _coordinates(model, study, policy):
    _need(set(model) == {"A", "channels", "state_units", "conditions", "dt_s", "hold"})
    _need(set(study) == {"initial", "plans", "cost_unit", "excluded", "expected_scenario_ids", "scenarios"})
    _need(set(policy) == {"state_names", "dt_s", "windows"})
    units, names = model["state_units"], policy["state_names"]
    _need(isinstance(units, list) and isinstance(names, list) and names and all(map(_text, names + units)))
    n = len(units)
    _need(len(set(names)) == len(names) == n and len(model["A"]) == n)
    _need(model["hold"] == "zoh" and _real(model["dt_s"]) and _real(policy["dt_s"])
          and model["dt_s"] == policy["dt_s"] > 0)
    _need(isinstance(model["conditions"], list) and all(map(_text, model["conditions"])))
    channels = {}
    vectors = [study["initial"], *model["A"]]
    for channel in model["channels"]:
        _need(set(channel) == {"name", "unit", "column"} and _text(channel["name"]) and _text(channel["unit"]))
        _need(channel["name"] not in channels)
        channels[channel["name"]] = channel["unit"]
        vectors.append(channel["column"])
    _need(channels and all(isinstance(x, list) and len(x) == n and all(map(_real, x)) for x in vectors))

    plans, expected, scenarios = study["plans"], study["expected_scenario_ids"], study["scenarios"]
    _need(plans and all(map(_text, plans)) and _text(study["cost_unit"]))
    _need(isinstance(expected, list) and expected and all(map(_text, expected)) and len(set(expected)) == len(expected))
    _need(len(plans) * len(expected) <= 64 and scenarios.keys() <= set(expected))
    first = next(iter(plans.values()))["samples"]
    ticks, controlled = len(first), set(first[0])
    _need(controlled <= channels.keys())
    for plan in plans.values():
        _need(set(plan) == {"samples", "cost"} and _real(plan["cost"]) and plan["cost"] >= 0)
        _need(isinstance(plan["samples"], list) and len(plan["samples"]) == ticks)
        for sample in plan["samples"]:
            _need(sample.keys() == controlled and all(map(_real, sample.values())))
    for series in scenarios.values():
        _need(isinstance(series, list) and len(series) == ticks)
        for sample in series:
            _need(sample.keys() == channels.keys() - controlled and all(map(_real, sample.values())))

    seen = set()
    _need(isinstance(policy["windows"], list) and policy["windows"])
    for rule in policy["windows"]:
        _need(_text(rule["id"]) and rule["id"] not in seen)
        seen.add(rule["id"])
        bounds = set(rule) - {"id", "index", "state", "unit", "start_step", "end_step"}
        _need(bounds and bounds <= {"min", "max"} and all(_real(rule[k]) for k in bounds))
        _need(len(bounds) == 1 or rule["min"] <= rule["max"])
        i, start, end = rule["index"], rule["start_step"], rule["end_step"]
        _need(type(i) is int and names.index(rule["state"]) == i and units[i] == rule["unit"])
        _need(type(start) is int and type(end) is int and 0 <= start <= end <= ticks)
    return {"hold": "zoh", "dt_s": model["dt_s"], "state_units": units, "channel_units": channels}


def _report(row, rules, states, conditions):
    report = row["report"]
    _need(set(report) == {"windows", "conditions", "physical_applicability", "verdict"})
    _need(report["physical_applicability"] == "unknown" and report["conditions"] == conditions)
    _need(isinstance(report["windows"], list))
    any_failure = False
    for window, rule in zip(report["windows"], rules, strict=True):
        _need(set(window) - set(rule) == {"min_value", "min_step", "max_value", "max_step", "first_violation", "verdict"})
        _same({k: window[k] for k in rule}, rule)
        # Only inspect the cited witnesses. The independent window scan belongs to A.
        for side in ("min", "max"):
            step = window[side + "_step"]
            _need(type(step) is int and rule["start_step"] <= step <= rule["end_step"])
            _same(window[side + "_value"], states[step][rule["index"]])
        low, high = window["min_value"], window["max_value"]
        _need(low <= high)
        lower, upper = rule.get("min", low), rule.get("max", high)
        failed = low < lower or high > upper
        _need(window["verdict"] == ("fail" if failed else "pass"))
        violation = window["first_violation"]
        if failed:
            _need(type(violation) is int and rule["start_step"] <= violation <= rule["end_step"])
            value = states[violation][rule["index"]]
            _need(low <= value <= high and not lower <= value <= upper)
        else:
            _need(violation is None)
        any_failure |= failed
    _need(report["verdict"] == ("fail" if any_failure else "pass"))


def _join(inputs):
    study, policy, model = inputs["study"], inputs["policy"], inputs["model"]
    meta = _coordinates(model, study, policy)
    supplied = [s for s in study["expected_scenario_ids"] if s in study["scenarios"]]
    keys = product(sorted(study["plans"]), supplied)
    _need(isinstance(inputs["pairs"], list) and isinstance(inputs["rows"], list))
    positions = {}
    for index, (key, pair, row) in enumerate(zip(keys, inputs["pairs"], inputs["rows"], strict=True)):
        name, scenario = key
        _need(set(pair) == {"plan", "scenario", "sequence"} and (pair["plan"], pair["scenario"]) == key)
        _need(set(row) == {"plan", "scenario", "trajectory", "report"} and (row["plan"], row["scenario"]) == key)
        seq, trace = pair["sequence"], row["trajectory"]
        _same({k: v for k, v in seq.items() if k != "samples"}, dict(meta, initial=study["initial"]))
        commands, disturbances = study["plans"][name]["samples"], study["scenarios"][scenario]
        _need(isinstance(seq["samples"], list))
        for tick, left, right in zip(seq["samples"], commands, disturbances, strict=True):
            _need(tick.keys() == meta["channel_units"].keys())
            for channel, actual in tick.items():
                _same(actual, left[channel] if channel in left else right[channel])
        _same({k: v for k, v in trace.items() if k != "states"}, dict(meta, conditions=model["conditions"]))
        states = trace["states"]
        _need(isinstance(states, list) and len(states) == len(commands) + 1)
        _same(states[0], study["initial"])
        _need(all(isinstance(x, list) and len(x) == len(states[0]) and all(map(_real, x)) for x in states))
        _report(row, policy["windows"], states, model["conditions"])
        positions[key] = index
    return positions


def _token(name):
    return name.replace("~", "~0").replace("/", "~1")


def _allocations(inputs):
    """Index each required observation by its source, independent of design order."""
    study, request, comparison = inputs["study"], inputs["request"], inputs["comparison"]
    original = {k: inputs[k] for k in ("rows", "policy", "model", "study")}
    boundary = "Finite schedules; sampled states only; sha256:" + sha256(_json(original).encode()).hexdigest()
    _need(set(request) == {"boundary", "parts", "changed", "interfaces", "requirements", "criteria", "designs"})
    _need(request["boundary"] == comparison["boundary"] == boundary and request["parts"] == ["schedule"])
    _need(request["changed"] == request["interfaces"] == [])
    _need(comparison["affected"] == comparison["recheck"] == comparison["conflicts"] == [])
    rules = request["criteria"]
    _same(rules["cost"], {"unit": study["cost_unit"], "part": "schedule", "min": 0, "objective": "min"})
    sources = {"cost": (None, None, "min")}
    for scenario in study["expected_scenario_ids"]:
        prefix = "/scenarios/" + _token(scenario)
        key = prefix + "/allowed"
        _same(rules[key], {"unit": "1", "part": "schedule", "min": 1, "objective": "none"})
        sources[key] = scenario, None, "min"
        for i, w in enumerate(inputs["policy"]["windows"]):
            for side in w.keys() & {"min", "max"}:
                key = "/".join([prefix, "windows", _token(w["id"]), side])
                _same(rules[key], {"unit": w["unit"], "part": "schedule", side: w[side], "objective": "none"})
                sources[key] = scenario, i, side
    requirements = request["requirements"]
    _need(sources.keys() == rules.keys() == {r["id"] for r in requirements})
    _need(isinstance(requirements, list) and len(requirements) == len(sources))
    for row in requirements:
        key = row["id"]
        scenario, window, side = sources[key]
        rule = rules[key]
        method = "declared plan cost" if scenario is None else "declared exclusions"
        _same(row, {
            "id": key, "statement": "Check " + key, "acceptance": f"{side} {rule[side]} {rule['unit']}",
            "verification_method": method if window is None else "sampled-window-limits",
            "evidence_kind": "inspection" if window is None else "simulation",
        })
    _same(comparison["trace"], {
        "schema": "noema.requirement-verification-matrix/1", "count": len(sources),
        "complete_count": len(sources), "needs_clarification_count": 0,
        "rows": [dict(r, gaps=[], status="complete") for r in requirements],
    })
    return sources


def _observations(inputs, positions, sources):
    study, request, findings = inputs["study"], inputs["request"], inputs["comparison"]["findings"]
    excluded = {}
    _need(isinstance(study["excluded"], list))
    for record in study["excluded"]:
        _need(set(record) == {"plan", "scenario", "basis"})
        key = record["plan"], record["scenario"]
        _need(key not in excluded and key[0] in study["plans"] and key[1] in study["expected_scenario_ids"])
        _need(isinstance(record["basis"], str) and record["basis"].strip())
        excluded[key] = record["basis"]

    seen = set()
    for design in request["designs"]:
        name, points = design["id"], design["observations"]
        _need(set(design) == {"id", "observations"} and name in study["plans"] and name not in seen)
        seen.add(name)
        gaps, failed = set(), set()
        for key, (scenario, window, side) in sources.items():
            pair = name, scenario
            rule = request["criteria"][key]
            if scenario is None:
                value, basis = study["plans"][name]["cost"], "/plans/" + _token(name) + "/cost"
            elif window is None:
                value, basis = int(pair not in excluded), excluded.get(pair, "No declared exclusion")
            elif pair not in positions:
                gaps.add(key)
                continue
            else:
                pos = positions[pair]
                value = inputs["rows"][pos]["report"]["windows"][window][side + "_value"]
                basis = f"/rows/{pos}/report/windows/{window}/{side}_value"
            _same(points[key], {"value": value, "unit": rule["unit"], "basis": basis})
            if value < rule.get("min", value) or value > rule.get("max", value):
                failed.add(key)
        _need(points.keys() == sources.keys() - gaps)
        _same(findings[name], {"gaps": sorted(gaps), "outside": sorted(failed)})
    _need(seen == study["plans"].keys() == findings.keys())


def _decision(study, comparison, decision):
    missing = [s for s in study["expected_scenario_ids"] if s not in study["scenarios"]]
    costs = {name: p["cost"] for name, p in study["plans"].items()}
    front = comparison["frontier"]
    _need(front == sorted(set(front)) and set(front) <= costs.keys())
    # Check a supplied one-objective certificate, never compute a new frontier.
    for name, finding in comparison["findings"].items():
        if finding["gaps"] or finding["outside"]:
            _need(name not in front)
        else:
            _need(front and costs[name] >= costs[front[0]])
            _need((name in front) == (costs[name] == costs[front[0]]))
    expected = "review" if missing or len(front) > 1 else "eligible" if front else "rejected"
    _need(comparison["status"] == expected)
    status = {"review": "tie", "eligible": "selected", "rejected": "infeasible"}[expected]
    _same(decision, {
        "status": "incomplete" if missing else status,
        "selected": front[0] if expected == "eligible" else None,
        "frontier": front, "costs": costs, "cost_unit": study["cost_unit"],
        "missing_scenario_ids": missing, "physical_applicability": "unknown",
    })


def check(inputs, parameters):
    try:
        _need(set(inputs) == {"model", "study", "policy", "pairs", "rows", "request", "comparison", "decision"})
        _need(set(inputs["comparison"]) == {
            "boundary", "status", "trace", "conflicts", "findings", "frontier", "affected", "recheck",
        })
        positions = _join(inputs)
        sources = _allocations(inputs)
        _observations(inputs, positions, sources)
        _decision(inputs["study"], inputs["comparison"], inputs["decision"])
        return True
    except (ArithmeticError, AttributeError, IndexError, KeyError, TypeError, ValueError):
        return False
