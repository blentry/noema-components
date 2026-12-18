"""Two coupled tanks, in m3 and seconds. Standard library only.

prepare(inputs, {}) emits a held model, sampled policy and named study.
account({**inputs, 'result': result}, {}) verifies the physics and returns a
model ledger. check takes the same two arguments and returns a boolean.
"""

from math import expm1, fsum, isclose, isfinite, log, log1p


_SCOPE = (
    "Two constant-geometry tanks, with signed transfer k*(V1-V2) from V1 to V2.",
    "Held nonnegative pump into V1 and constant nonnegative demand from V2.",
    "No spills, empty-tank cutoffs, leaks, other flows or nonlinear discharge.",
    "After any capacity or nonnegativity breach, continuation is counterfactual only.",
    "Modeled volumes are not measurements; physical applicability needs separate evidence.",
)


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _fields(value, names, where):
    _require(isinstance(value, dict) and value.keys() == names, f"Invalid {where} fields: expected {sorted(names)}")


def _number(value):
    return type(value) in (int, float) and isfinite(value)


def _nonnegative(value):
    return _number(value) and value >= 0


def _name(value):
    return isinstance(value, str) and value.strip() == value and bool(value)


def _validate(inputs, parameters, *, completed=False):
    _fields(parameters, set(), "parameters")
    fields = {"model", "plans", "scenarios", "expected_scenario_ids", "constraints"}
    _fields(inputs, fields | {"result"} if completed else fields, "tank study")
    model = inputs["model"]
    _fields(model, {"initial_V1_m3", "initial_V2_m3", "k_per_s", "dt_s", "steps"}, "model")
    n = model["steps"]
    _require(type(n) is int and n > 0, "Expected a positive integer step count")
    _require(_number(model["dt_s"]) and model["dt_s"] > 0, "Expected a positive period in seconds")
    for field in ("initial_V1_m3", "initial_V2_m3", "k_per_s"):
        _require(_nonnegative(model[field]), f"Expected nonnegative finite {field}")
    limits = inputs["constraints"]
    _fields(limits, {"max_V1_m3", "max_V2_m3", "min_terminal_V2_m3"}, "constraints")
    _require(all(map(_nonnegative, limits.values())), "Expected nonnegative finite limits in m3")

    plans, scenarios = inputs["plans"], inputs["scenarios"]
    _require(isinstance(plans, dict) and plans and all(map(_name, plans)), "Expected named pump plans")
    for name, plan in plans.items():
        _fields(plan, {"pump_rate_m3_per_s"}, name)
        rates = plan["pump_rate_m3_per_s"]
        _require(isinstance(rates, list) and len(rates) == n and all(map(_nonnegative, rates)),
                 f"{name}: expected one nonnegative pump rate in m3/s per step")
    expected = inputs["expected_scenario_ids"]
    _require(isinstance(expected, list) and expected and all(map(_name, expected))
             and len(expected) == len(set(expected)) and isinstance(scenarios, dict)
             and scenarios.keys() <= set(expected), "Expected unique IDs and no undeclared scenarios")
    for name, scenario in scenarios.items():
        _fields(scenario, {"demand_rate_m3_per_s"}, name)
        _require(_nonnegative(scenario["demand_rate_m3_per_s"]), f"{name}: expected constant demand in m3/s")
    return model


def _advance(v1, v2, k, pump, demand, t):
    # S'=pump-demand, D'=pump+demand-2*k*D, with S=V1+V2 and D=V1-V2.
    if k == 0:
        return v1 + pump * t, v2 - demand * t
    delta_s = (pump - demand) * t
    delta_d = (pump + demand - 2 * k * (v1 - v2)) * (-expm1(-2 * k * t) / (2 * k))
    return v1 + (delta_s + delta_d) / 2, v2 + (delta_s - delta_d) / 2


def _interior(volumes, k, pump, demand, dt, segment, limits):
    # V1'=a-b exp(-2kt), V2'=a+b exp(-2kt). At most one isolated root
    # can occur in the open interval. Endpoints belong to the sampled check.
    a = (pump - demand) / 2
    b = k * (volumes[0] - volumes[1]) - (pump + demand) / 2
    if not k or not a or abs(b) <= abs(a):
        return None
    index = 0 if (a > 0) == (b > 0) else 1
    relative = (abs(b) - abs(a)) / abs(a)
    exponent = log1p(relative) if isfinite(relative) else log(abs(b)) - log(abs(a))
    offset = exponent / (2 * k)
    if not 0 < offset < dt:
        return None
    state = "V1" if index == 0 else "V2"
    value = _advance(*volumes, k, pump, demand, offset)[index]
    high = limits[f"max_{state}_m3"]
    if 0 <= value <= high:
        return None
    return {"tank": index + 1, "segment": segment, "offset_s": offset,
            "volume_m3": value, "limit_m3": 0 if value < 0 else high}


def _solution(model, limits, rates, demand):
    k, dt = model["k_per_s"], model["dt_s"]
    states = [(model["initial_V1_m3"], model["initial_V2_m3"])]
    breaches = []
    for segment, pump in enumerate(rates, 1):
        point = _interior(states[-1], k, pump, demand, dt, segment, limits)
        if point:
            breaches.append(point)
        end = _advance(*states[-1], k, pump, demand, dt)
        _require(all(map(_number, end)), "Nonfinite analytic trajectory")
        states.append(end)
    return states, breaches


def _basis(breaches):
    return "; ".join(
        f"V{point['tank']} interior extremum in segment {point['segment']} at +{point['offset_s']} s: "
        f"{point['volume_m3']} m3 {'<' if point['volume_m3'] < 0 else '>'} {point['limit_m3']} m3"
        for point in breaches
    )


def prepare(inputs, parameters):
    """Map raw SI inputs; only interior extrema add exclusions to the sampled study."""
    raw = _validate(inputs, parameters)
    k, dt, n = raw["k_per_s"], raw["dt_s"], raw["steps"]
    model = {
        "A": [[-k, k], [k, -k]], "dt_s": dt, "hold": "zoh", "state_units": ["m3", "m3"],
        "channels": [
            {"name": "pump", "unit": "m3/s", "column": [1, 0]},
            {"name": "demand", "unit": "m3/s", "column": [0, -1]},
        ],
        "conditions": list(_SCOPE),
    }
    limits = inputs["constraints"]
    windows = [
        {"id": name, "state": name, "index": index, "unit": "m3", "start_step": 0,
         "end_step": n, "min": 0, "max": limits[f"max_{name}_m3"]}
        for index, name in enumerate(("V1", "V2"))
    ]
    windows.append({"id": "terminal", "state": "V2", "index": 1, "unit": "m3",
                    "start_step": n, "end_step": n, "min": limits["min_terminal_V2_m3"]})
    policy = {"state_names": ["V1", "V2"], "dt_s": dt, "windows": windows}
    demands = {name: value["demand_rate_m3_per_s"] for name, value in inputs["scenarios"].items()}
    plans, excluded = {}, []
    for name, plan in inputs["plans"].items():
        rates = plan["pump_rate_m3_per_s"]
        cost = dt * fsum(rates)
        _require(isfinite(cost), f"{name}: nonfinite pumped volume")
        plans[name] = {"samples": [{"pump": p} for p in rates], "cost": cost}
        for scenario, demand in demands.items():
            _, breaches = _solution(raw, limits, rates, demand)
            if breaches:
                excluded.append({"plan": name, "scenario": scenario, "basis": _basis(breaches)})
    study = {
        "initial": [raw["initial_V1_m3"], raw["initial_V2_m3"]],
        "plans": plans, "cost_unit": "m3", "excluded": excluded,
        "expected_scenario_ids": inputs["expected_scenario_ids"].copy(),
        "scenarios": {name: [{"demand": d} for _ in range(n)] for name, d in demands.items()},
    }
    return {"model": model, "policy": policy, "study": study}


def _same(actual, expected, label):
    _require(_number(actual) and _number(expected)
             and isclose(actual, expected, abs_tol=2e-9, rel_tol=2e-8), f"Incorrect {label}")


def _read_states(row, model, limits):
    """Check the physical bindings of the constraints, not the scanner's statistics."""
    trajectory, report = row["trajectory"], row["report"]
    _require(trajectory["hold"] == "zoh" and _number(trajectory["dt_s"])
             and trajectory["dt_s"] == model["dt_s"] and trajectory["state_units"] == ["m3", "m3"]
             and trajectory["channel_units"] == {"pump": "m3/s", "demand": "m3/s"},
             "Incorrect flow or volume units, hold or sample time")
    _require(trajectory["conditions"] == list(_SCOPE) == report["conditions"]
             and report["physical_applicability"] == "unknown", "Incorrect physical scope")
    n = model["steps"]
    windows = report["windows"]
    _require(isinstance(windows, list) and len(windows) == 3, "Expected two capacity limits and a terminal target")
    for window, name, index, start, bounds in zip(
        windows, ("V1", "V2", "terminal"), (0, 1, 1), (0, 0, n),
        ({"min": 0, "max": limits["max_V1_m3"]}, {"min": 0, "max": limits["max_V2_m3"]},
         {"min": limits["min_terminal_V2_m3"]}), strict=True,
    ):
        _require(isinstance(window, dict) and window["id"] == name and window["unit"] == "m3"
                 and window["state"] == ("V1", "V2")[index]
                 and all(type(window[k]) is int for k in ("index", "start_step", "end_step"))
                 and (window["index"], window["start_step"], window["end_step"]) == (index, start, n)
                 and window.keys() & {"min", "max"} == bounds.keys()
                 and all(_number(window[key]) and window[key] == value for key, value in bounds.items()),
                 f"Incorrect {name} tank or limit mapping")
    states = trajectory["states"]
    _require(isinstance(states, list) and len(states) == n + 1
             and all(isinstance(v, list) and len(v) == 2 and all(map(_number, v)) for v in states),
             "Expected two finite volumes at every sample boundary")
    return states


def _transfer(k, dt, difference, pump, demand):
    """Integrate the signed flow k*D over one interval without differencing reported volumes."""
    if k == 0:
        return 0.0
    x = 2 * k * dt
    mean = -expm1(-x) / x if x else 1.0
    # Avoid cancellation in the small forced-flow contribution for small k*dt.
    forced = x * (0.5 - x / 6 + x * x / 24) if x < 1e-4 else 1 - mean
    return dt * (k * difference * mean + (pump + demand) * forced / 2)


def _balance(model, limits, rates, demand, row):
    states = _read_states(row, model, limits)
    predicted, breaches = _solution(model, limits, rates, demand)
    dt = model["dt_s"]
    first, transfers = None, []
    for step, ((v1, v2), (ref1, ref2)) in enumerate(zip(states, predicted, strict=True)):
        _same(v1, ref1, f"V1 at step {step}")
        _same(v2, ref2, f"V2 at step {step}")
        if first is None and not (0 <= v1 <= limits["max_V1_m3"] and 0 <= v2 <= limits["max_V2_m3"]):
            first = step
        if step == 0:
            continue
        before1, before2 = states[step - 1]
        pump = rates[step - 1]
        exchange = _transfer(model["k_per_s"], dt, before1 - before2, pump, demand)
        transfers.append(exchange)
        _same(v1 - before1, pump * dt - exchange, f"V1 balance in segment {step}")
        _same(v2 - before2, exchange - demand * dt, f"V2 balance in segment {step}")
        _same(fsum((v1, v2, -before1, -before2)), (pump - demand) * dt, f"total balance in segment {step}")

    pumped, drawn, exchange = fsum(rate * dt for rate in rates), demand * dt * len(rates), fsum(transfers)
    delta1, delta2 = (states[-1][i] - states[0][i] for i in (0, 1))
    _same(delta1, pumped - exchange, "total V1 balance")
    _same(delta2, exchange - drawn, "total V2 balance")
    _same(delta1 + delta2, pumped - drawn, "combined balance")
    supported = first is None and not breaches
    return {
        "plan": row["plan"], "scenario": row["scenario"],
        "pumped_m3": pumped, "demand_m3": drawn, "transfer_1_to_2_m3": exchange,
        "delta_V1_m3": delta1, "delta_V2_m3": delta2,
        "V1_residual_m3": fsum((pumped, -exchange, -delta1)),
        "V2_residual_m3": fsum((exchange, -drawn, -delta2)),
        "total_residual_m3": fsum((pumped, -drawn, -delta1, -delta2)),
        "first_sampled_bound_violation": first, "interior_violations": breaches,
        "physical_terminal_supported": supported,
        "terminal_basis": "bounded model prediction" if supported else "counterfactual no-spill model only",
    }


def _review_screening(result, balances, plans, missing):
    """Verify evidence and the physical veto only; do not reproduce plan ranking."""
    expected = {
        (row["plan"], row["scenario"]): _basis(row["interior_violations"])
        for row in balances if row["interior_violations"]
    }
    excluded = result["excluded"]
    _require(isinstance(excluded, list) and len(excluded) == len(expected), "Incorrect interior exclusions")
    for item in excluded:
        _fields(item, {"plan", "scenario", "basis"}, "interior exclusion")
        pair = item["plan"], item["scenario"]
        _require(pair in expected and expected.pop(pair) == item["basis"], "Incorrect interior violation basis")

    decision = result["decision"]
    frontier, selected = decision["frontier"], decision["selected"]
    _require(isinstance(frontier, list) and all(name in plans for name in frontier)
             and len(set(frontier)) == len(frontier), "Invalid plan frontier")
    _require(selected is None or selected in frontier, "Selected plan outside the frontier")
    _require(not missing or not frontier, "An incomplete study cannot establish feasibility")
    blocked = {row["plan"] for row in balances if not row["physical_terminal_supported"]}
    _require(blocked.isdisjoint(frontier), "A plan exceeds a physical bound in a required scenario")
    return [item.copy() for item in excluded]


def _audit(inputs, parameters):
    model = _validate(inputs, parameters, completed=True)
    plans, scenarios = inputs["plans"], inputs["scenarios"]
    missing = [name for name in inputs["expected_scenario_ids"] if name not in scenarios]
    result = inputs["result"]
    decision, rows = result["decision"], result["rows"]
    _require(isinstance(decision, dict), "Expected a decision with pumped volumes")
    reported = decision["missing_scenario_ids"]
    _require(isinstance(reported, list) and len(reported) == len(missing) and set(reported) == set(missing)
             and (decision["status"] == "incomplete") == bool(missing), "Incorrect scenario coverage")
    _require(decision["physical_applicability"] == "unknown", "A modeled result is not physical validation")
    _require(decision["cost_unit"] == "m3", "Pump costs must be volumes in m3")
    _fields(decision.get("costs"), plans.keys(), "pump costs")
    pumped = {}
    for name, plan in plans.items():
        pumped[name] = fsum(p * model["dt_s"] for p in plan["pump_rate_m3_per_s"])
        _same(decision["costs"][name], pumped[name], f"pumped volume for {name}")

    _require(isinstance(rows, list) and len(rows) == len(plans) * len(scenarios), "Incorrect row count")
    balances, seen = [], set()
    for row in rows:
        plan, scenario = row["plan"], row["scenario"]
        pair = plan, scenario
        _require(plan in plans and scenario in scenarios and pair not in seen, "Unexpected or duplicate plan/scenario")
        seen.add(pair)
        balance = _balance(model, inputs["constraints"], plans[plan]["pump_rate_m3_per_s"],
                           scenarios[scenario]["demand_rate_m3_per_s"], row)
        balances.append(balance)
    exclusions = _review_screening(result, balances, plans, missing)
    return {
        "verdict": "pass", "model_scope": list(_SCOPE),
        "status": "incomplete" if missing else "complete", "missing_scenario_ids": missing,
        "pumped_m3": pumped, "balances": balances, "exclusions": exclusions,
    }


def account(inputs, parameters):
    """A pass verifies mathematics, not measurements, compliance or optimality.

    result.excluded must be the actual study.excluded, alongside rows and decision.
    physical_terminal_supported concerns the two volume bounds in the stated
    model, not the terminal service target. Positive exchange flows from 1 to 2.
    A reported counterfactual is checkable but cannot support a selected plan.
    """
    try:
        return _audit(inputs, parameters)
    except (KeyError, TypeError, ArithmeticError) as error:
        raise ValueError(f"Invalid two-tank accounting data: {error}") from error


def check(inputs, parameters):
    """Boolean form of account for callers that do not need the balance details."""
    try:
        account(inputs, parameters)
        return True
    except ValueError:
        return False
