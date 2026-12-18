"""Connect finite held schedules and sampled limits to engineering-study."""

from copy import deepcopy
from hashlib import sha256
from json import dumps
from math import isfinite


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _fields(value, *keys):
    _require(isinstance(value, dict) and value.keys() == set(keys), f"Expected fields {keys}")


def _label(value):
    return isinstance(value, str) and bool(value) and value.strip() == value


def _number(value):
    try:
        return type(value) in (int, float) and isfinite(value)
    except OverflowError:
        return False


def _vector(values, size):
    return isinstance(values, list) and len(values) == size and all(map(_number, values))


def _samples(rows, names, length):
    _require(isinstance(rows, list) and len(rows) == length, "Mismatched schedule length")
    for row in rows:
        _require(isinstance(row, dict) and all(map(_label, row)), "Expected named input samples")
        if names is None:
            names = set(row)
        _require(row.keys() == names and all(map(_number, row.values())), "Invalid sample channels or values")
    return names


def _study(study):
    _fields(study, "initial", "plans", "cost_unit", "scenarios", "expected_scenario_ids", "excluded")
    plans, scenarios, expected = study["plans"], study["scenarios"], study["expected_scenario_ids"]
    _require(isinstance(plans, dict) and plans and all(map(_label, plans)), "Expected named plans")
    _require(isinstance(expected, list) and expected and all(map(_label, expected))
             and len(set(expected)) == len(expected), "Expected distinct scenario IDs")
    _require(isinstance(scenarios, dict) and scenarios.keys() <= set(expected), "Unexpected scenario")
    _require(len(expected) * len(plans) <= 64, "At most 64 plan and scenario combinations")
    _require(_label(study["cost_unit"]), "Missing cost unit")
    initial = study["initial"]
    _require(isinstance(initial, list) and initial and all(map(_number, initial)), "Invalid initial state")

    length = commands = disturbances = None
    for plan in plans.values():
        _fields(plan, "cost", "samples")
        _require(_number(plan["cost"]) and plan["cost"] >= 0, "Expected a finite nonnegative cost")
        if length is None:
            _require(isinstance(plan["samples"], list) and plan["samples"], "Empty schedule")
            length = len(plan["samples"])
        commands = _samples(plan["samples"], commands, length)
    for rows in scenarios.values():
        disturbances = _samples(rows, disturbances, length)
        _require(commands.isdisjoint(disturbances), "Plan and scenario channels overlap")

    excluded = {}
    _require(isinstance(study["excluded"], list), "Expected an exclusion list")
    for item in study["excluded"]:
        _fields(item, "plan", "scenario", "basis")
        key = item["plan"], item["scenario"]
        _require(all(map(_label, key)) and key[0] in plans and key[1] in expected and key not in excluded,
                 "Unknown or repeated exclusion")
        _require(isinstance(item["basis"], str) and item["basis"].strip(), "Missing exclusion basis")
        excluded[key] = item["basis"]
    return length, commands, disturbances, excluded


def _layout(model, study):
    length, commands, disturbances, excluded = _study(study)
    _fields(model, "A", "channels", "state_units", "dt_s", "hold", "conditions")
    units, matrix = model["state_units"], model["A"]
    size = len(study["initial"])
    _require(isinstance(units, list) and len(units) == size and all(map(_label, units)), "State units")
    _require(isinstance(matrix, list) and len(matrix) == size and all(_vector(r, size) for r in matrix),
             "Expected a finite square generator in the initial state order")
    _require(model["hold"] == "zoh" and _number(model["dt_s"]) and model["dt_s"] > 0, "Invalid hold")
    _require(isinstance(model["conditions"], list) and all(map(_label, model["conditions"])), "Conditions")
    _require(isinstance(model["channels"], list) and model["channels"], "Missing model channels")
    channels = {}
    for channel in model["channels"]:
        _fields(channel, "name", "unit", "column")
        name = channel["name"]
        _require(_label(name) and name not in channels and _label(channel["unit"])
                 and _vector(channel["column"], size), "Invalid or duplicate model channel")
        channels[name] = channel["unit"]
    _require(commands <= channels.keys() and (disturbances is None or commands | disturbances == channels.keys()),
             "Schedules must cover exactly the model channels")
    metadata = {key: model[key] for key in ("dt_s", "hold", "state_units")}
    return {**metadata, "channel_units": channels}, length, excluded


def _pairs(study):
    for name in sorted(study["plans"]):
        for scenario in study["expected_scenario_ids"]:
            if scenario in study["scenarios"]:
                yield name, scenario


def expand(inputs, parameters):
    """Expand every supplied pair, even when declared ineligible for selection."""
    _fields(inputs, "model", "study")
    study = inputs["study"]
    metadata, _, _ = _layout(inputs["model"], study)
    result = []
    for name, scenario in _pairs(study):
        ticks = zip(study["plans"][name]["samples"], study["scenarios"][scenario], strict=True)
        sequence = {**deepcopy(metadata), "initial": study["initial"].copy(),
                    "samples": [command | disturbance for command, disturbance in ticks]}
        result.append({"plan": name, "scenario": scenario, "sequence": sequence})
    return result


def _windows(policy, metadata, length):
    _fields(policy, "state_names", "dt_s", "windows")
    names, windows = policy["state_names"], policy["windows"]
    _require(_number(policy["dt_s"]) and policy["dt_s"] == metadata["dt_s"], "Different sample period")
    _require(isinstance(names, list) and all(map(_label, names))
             and len(set(names)) == len(names) == len(metadata["state_units"]), "State names")
    _require(isinstance(windows, list) and windows, "No sampled limits")
    seen = set()
    for rule in windows:
        _require(isinstance(rule, dict), "Expected a window")
        bounds = rule.keys() & {"min", "max"}
        _fields(rule, "id", "state", "unit", "index", "start_step", "end_step", *bounds)
        _require(_label(rule["id"]) and rule["id"] not in seen, "Invalid or duplicate window ID")
        seen.add(rule["id"])
        i, left, right = rule["index"], rule["start_step"], rule["end_step"]
        _require(type(i) is int and 0 <= i < len(names) and names[i] == rule["state"]
                 and metadata["state_units"][i] == rule["unit"], "Mismatched window coordinate")
        _require(type(left) is int and type(right) is int and 0 <= left <= right <= length, "Window range")
        _require(bounds and all(_number(rule[b]) for b in bounds)
                 and (len(bounds) == 1 or rule["min"] <= rule["max"]), "Invalid window bounds")
    return windows


def _report(row, key, study, windows, metadata, length, conditions):
    _fields(row, "plan", "scenario", "trajectory", "report")
    _require((row["plan"], row["scenario"]) == key, "Repeat result out of order")
    trace, report = row["trajectory"], row["report"]
    _fields(trace, *metadata, "conditions", "states")
    states = trace["states"]
    _require(_number(trace["dt_s"]) and all(trace[k] == v for k, v in metadata.items())
             and trace["conditions"] == conditions
             and isinstance(states, list) and len(states) == length + 1 and states[0] == study["initial"]
             and all(_vector(x, len(study["initial"])) for x in states), "Mismatched trajectory")
    _fields(report, "physical_applicability", "verdict", "windows", "conditions")
    _require(report["physical_applicability"] == "unknown" and report["conditions"] == conditions
             and isinstance(report["windows"], list), "Unverified window report")
    failed = False
    for rule, observed in zip(windows, report["windows"], strict=True):
        _fields(observed, *rule, "min_value", "max_value", "min_step", "max_step", "first_violation", "verdict")
        _require(all(type(observed[k]) is type(v) and observed[k] == v for k, v in rule.items()),
                 "Window does not match policy")
        for bound in ("min", "max"):
            step, value = observed[bound + "_step"], observed[bound + "_value"]
            _require(type(step) is int and rule["start_step"] <= step <= rule["end_step"]
                     and _number(value) and value == states[step][rule["index"]], "Invalid window witness")
        violation = observed["first_violation"]
        if violation is not None:
            _require(type(violation) is int and rule["start_step"] <= violation <= rule["end_step"],
                     "Invalid violation step")
            failed = True
        _require(observed["verdict"] == ("pass" if violation is None else "fail"), "Inconsistent window result")
    _require(report["verdict"] == ("fail" if failed else "pass"), "Inconsistent sampled verdict")
    return report["windows"]


def _escape(name):
    return name.replace("~", "~0").replace("/", "~1")


def criteria(inputs, parameters):
    """Allocate each actual limit separately. A missing scenario has no measured values."""
    _fields(inputs, "model", "study", "policy", "rows")
    model, study, rows = inputs["model"], inputs["study"], inputs["rows"]
    metadata, length, excluded = _layout(model, study)
    windows = _windows(inputs["policy"], metadata, length)
    _require(isinstance(rows, list), "Expected repeat results")
    reports = {}
    for pos, (key, row) in enumerate(zip(_pairs(study), rows, strict=True)):
        reports[key] = pos, _report(row, key, study, windows, metadata, length, model["conditions"])

    rules, requirements = {}, []
    designs = {name: {} for name in sorted(study["plans"])}

    def allocate(key, unit, bound, limit, method, objective="none"):
        rules[key] = {"part": "schedule", "unit": unit, bound: limit, "objective": objective}
        requirements.append({
            "id": key, "statement": f"Check {key}", "acceptance": f"{bound} {limit} {unit}",
            "verification_method": method,
            "evidence_kind": "simulation" if method == "sampled-window-limits" else "inspection",
        })

    allocate("cost", study["cost_unit"], "min", 0, "declared plan cost", "min")
    for name, observations in designs.items():
        observations["cost"] = {"unit": study["cost_unit"], "value": study["plans"][name]["cost"],
                                "basis": f"/plans/{_escape(name)}/cost"}
    for scenario in study["expected_scenario_ids"]:
        prefix = f"/scenarios/{_escape(scenario)}"
        key = prefix + "/allowed"
        allocate(key, "1", "min", 1, "declared exclusions")
        for name, observations in designs.items():
            basis = excluded.get((name, scenario))
            observations[key] = {"unit": "1", "value": int(basis is None),
                                 "basis": basis or "No declared exclusion"}
        for i, rule in enumerate(windows):
            for bound in ("min", "max"):
                if bound not in rule:
                    continue
                key = f"{prefix}/windows/{_escape(rule['id'])}/{bound}"
                allocate(key, rule["unit"], bound, rule[bound], "sampled-window-limits")
                for name, observations in designs.items():
                    if (name, scenario) in reports:
                        pos, measured = reports[name, scenario]
                        observations[key] = {
                            "value": measured[i][bound + "_value"], "unit": rule["unit"],
                            "basis": f"/rows/{pos}/report/windows/{i}/{bound}_value",
                        }

    # Bind the returned comparison to these inputs, including rows with identical extrema.
    fingerprint = sha256(dumps(inputs, sort_keys=True, allow_nan=False).encode()).hexdigest()
    return {
        "boundary": "Finite schedules; sampled states only; sha256:" + fingerprint,
        "parts": ["schedule"], "changed": [], "interfaces": [],
        "requirements": requirements, "criteria": rules,
        "designs": [{"id": name, "observations": values} for name, values in designs.items()],
    }


def conclude(inputs, parameters):
    """Interpret the checked frontier without ranking or breaking cost ties."""
    _fields(inputs, "study", "comparison")
    study, comparison = inputs["study"], inputs["comparison"]
    _study(study)
    costs = {name: plan["cost"] for name, plan in study["plans"].items()}
    missing = [s for s in study["expected_scenario_ids"] if s not in study["scenarios"]]
    findings = comparison["findings"]
    frontier = comparison["frontier"]
    _require(findings.keys() == costs.keys() and isinstance(frontier, list) and all(map(_label, frontier))
             and len(set(frontier)) == len(frontier) and set(frontier) <= costs.keys(), "Wrong candidates")
    if missing or any(f["gaps"] for f in findings.values()):
        status, frontier = "incomplete", []
    else:
        status = "infeasible" if not frontier else "selected" if len(frontier) == 1 else "tie"
        _require(comparison["status"] == {"infeasible": "rejected", "selected": "eligible", "tie": "review"}[status]
                 and not comparison["conflicts"] and not any(findings[p]["outside"] for p in frontier),
                 "Inconsistent comparison")
    return {
        "status": status, "selected": frontier[0] if status == "selected" else None,
        "frontier": frontier.copy(), "costs": costs, "cost_unit": study["cost_unit"],
        "missing_scenario_ids": missing, "physical_applicability": "unknown",
    }
