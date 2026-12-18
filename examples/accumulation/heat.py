"""Single-node heat balance for held heater power and a fixed ambient per scenario.

prepare(inputs, {}) maps the original SI declarations to model, policy and study.
check({**inputs, 'result': result}, {}) verifies that study's physical calculation.
account({**inputs, 'result': result}, {}) returns the verified energy ledger in J.
No solver, window evaluator, selection routine or Noema installation is required.
"""

from math import expm1, fsum, isclose, isfinite


_CONDITIONS = (
    "One uniform thermal node in K with constant heat capacity and linear conductance.",
    "Heater power is fully deposited as heat and held constant over each sample interval.",
    "Ambient temperature is constant per scenario; no radiation, phase change or other heat paths.",
    "Limits concern sample boundaries only; physical applicability needs separate evidence.",
)


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _fields(value, names, where):
    _require(isinstance(value, dict) and value.keys() == names, f"Invalid fields in {where}: expected {sorted(names)}")


def _number(value):
    return type(value) in (int, float) and isfinite(value)


def _name(value):
    return isinstance(value, str) and value.strip() == value and bool(value)


def _domain(inputs, parameters, *, completed=False):
    _fields(parameters, set(), "parameters")
    fields = {"model", "plans", "scenarios", "expected_scenario_ids", "constraints"}
    if completed:
        fields.add("result")
    _fields(inputs, fields, "heat study")
    model = inputs["model"]
    _fields(model, {"Cth_J_per_K", "G_W_per_K", "initial_temperature_K", "dt_s", "steps"}, "model")
    steps = model["steps"]
    _require(type(steps) is int and steps > 0, "Expected a positive integer step count")
    for key in ("Cth_J_per_K", "dt_s"):
        _require(_number(model[key]) and model[key] > 0, f"Expected positive finite {key}")
    for key in ("G_W_per_K", "initial_temperature_K"):
        _require(_number(model[key]) and model[key] >= 0, f"Expected nonnegative finite {key}")
    limits = inputs["constraints"]
    _fields(limits, {"max_sample_temperature_K", "min_terminal_temperature_K"}, "constraints")
    _require(all(_number(v) and v >= 0 for v in limits.values()), "Limits must be in kelvin")

    plans, scenarios = inputs["plans"], inputs["scenarios"]
    _require(isinstance(plans, dict) and plans and all(map(_name, plans)), "Expected named plans")
    for name, plan in plans.items():
        _fields(plan, {"power_W"}, name)
        powers = plan["power_W"]
        _require(isinstance(powers, list) and len(powers) == steps
                 and all(_number(p) and p >= 0 for p in powers),
                 f"{name}: expected one nonnegative heater power in W per step")

    expected = inputs["expected_scenario_ids"]
    _require(isinstance(scenarios, dict) and isinstance(expected, list) and expected
             and all(map(_name, expected)) and len(expected) == len(set(expected))
             and scenarios.keys() <= set(expected), "Expected distinct IDs and no undeclared scenarios")
    for name, scenario in scenarios.items():
        _fields(scenario, {"ambient_temperature_K"}, name)
        ambient = scenario["ambient_temperature_K"]
        _require(_number(ambient) and ambient >= 0, f"{name}: expected a constant ambient in kelvin")
    return model


def prepare(inputs, parameters):
    """Translate Cth*dT/dt = P - G*(T - Ta) and the two sampled constraints."""
    raw = _domain(inputs, parameters)
    capacity, dt, steps = raw["Cth_J_per_K"], raw["dt_s"], raw["steps"]
    rate = raw["G_W_per_K"] / capacity
    _require(isfinite(rate) and isfinite(1 / capacity), "Nonfinite thermal coefficient")
    model = {
        "A": [[-rate]], "dt_s": dt, "hold": "zoh", "state_units": ["K"],
        "channels": [
            {"name": "power", "unit": "W", "column": [1 / capacity]},
            {"name": "ambient", "unit": "K", "column": [rate]},
        ],
        "conditions": list(_CONDITIONS),
    }
    limits = inputs["constraints"]
    coordinate = {"state": "temperature", "index": 0, "unit": "K", "end_step": steps}
    policy = {
        "state_names": ["temperature"], "dt_s": dt,
        "windows": [
            {**coordinate, "id": "temperature", "start_step": 0, "max": limits["max_sample_temperature_K"]},
            {**coordinate, "id": "terminal", "start_step": steps, "min": limits["min_terminal_temperature_K"]},
        ],
    }
    plans = {}
    for name, plan in inputs["plans"].items():
        powers = plan["power_W"]
        energy = dt * fsum(powers)
        _require(isfinite(energy), f"{name}: nonfinite heater energy")
        plans[name] = {"samples": [{"power": p} for p in powers], "cost": energy}
    study = {
        "initial": [raw["initial_temperature_K"]], "plans": plans, "cost_unit": "J",
        "scenarios": {name: [{"ambient": scenario["ambient_temperature_K"]} for _ in range(steps)]
                      for name, scenario in inputs["scenarios"].items()},
        "expected_scenario_ids": inputs["expected_scenario_ids"].copy(), "excluded": [],
    }
    return {"model": model, "policy": policy, "study": study}


def _same(actual, expected, quantity):
    _require(_number(actual) and _number(expected)
             and isclose(actual, expected, abs_tol=2e-9, rel_tol=2e-8), f"Incorrect {quantity}")


def _check_coordinates(row, raw, limits):
    """Check bindings of physical quantities, leaving statistics to the window scanner."""
    trace, report = row["trajectory"], row["report"]
    _require(trace["hold"] == "zoh" and _number(trace["dt_s"]) and trace["dt_s"] == raw["dt_s"]
             and trace["state_units"] == ["K"]
             and trace["channel_units"] == {"power": "W", "ambient": "K"}, "Incorrect trajectory units or hold")
    _require(trace["conditions"] == list(_CONDITIONS) == report["conditions"]
             and report["physical_applicability"] == "unknown", "Incorrect thermal assumptions")
    steps = raw["steps"]
    windows = report["windows"]
    _require(isinstance(windows, list) and len(windows) == 2, "Expected two heat constraints")
    mappings = (
        ("temperature", 0, "max", limits["max_sample_temperature_K"]),
        ("terminal", steps, "min", limits["min_terminal_temperature_K"]),
    )
    for window, (name, start, bound, value) in zip(windows, mappings, strict=True):
        _require(window["id"] == name and window["state"] == "temperature" and window["unit"] == "K"
                 and all(type(window[k]) is int for k in ("index", "start_step", "end_step"))
                 and (window["index"], window["start_step"], window["end_step"]) == (0, start, steps)
                 and window.keys() & {"min", "max"} == {bound}
                 and _number(window[bound]) and window[bound] == value, "Incorrect thermal limit mapping")
    states = trace["states"]
    _require(isinstance(states, list) and len(states) == steps + 1
             and all(isinstance(x, list) and len(x) == 1 and _number(x[0]) and x[0] >= 0 for x in states),
             "Expected one absolute temperature per sample boundary")
    return [x[0] for x in states]


def _balance(raw, temperatures, powers, ambient):
    capacity, conductance, dt = raw["Cth_J_per_K"], raw["G_W_per_K"], raw["dt_s"]
    x = conductance * dt / capacity
    _require(isfinite(x), "Nonfinite thermal time ratio")
    # phi is the interval mean of exp(-G*t/C). The zero limit is insulated.
    phi = -expm1(-x) / x if x else 1.0
    predicted = raw["initial_temperature_K"]
    _same(temperatures[0], predicted, "initial temperature")
    losses = []
    for k, power in enumerate(powers):
        # Propagate an independent analytic state, never resetting to a reported sample.
        predicted += (power - conductance * (predicted - ambient)) * (dt / capacity) * phi
        _same(temperatures[k + 1], predicted, f"temperature at step {k + 1}")
        # Integrate G*(T-Ta) analytically instead of inferring loss from the balance.
        loss = dt * (conductance * (temperatures[k] - ambient) * phi + power * (1 - phi))
        stored = capacity * (temperatures[k + 1] - temperatures[k])
        _same(stored + loss, power * dt, f"heat balance at step {k + 1}")
        losses.append(loss)
    supplied = fsum(p * dt for p in powers)
    stored = capacity * (temperatures[-1] - temperatures[0])
    loss = fsum(losses)
    _same(stored + loss, supplied, "total heat balance")
    return {"supplied_J": supplied, "stored_delta_J": stored, "loss_to_ambient_J": loss,
            "residual_J": fsum((supplied, -stored, -loss))}


def _audit(inputs, parameters):
    raw = _domain(inputs, parameters, completed=True)
    plans, scenarios = inputs["plans"], inputs["scenarios"]
    missing = [name for name in inputs["expected_scenario_ids"] if name not in scenarios]
    result = inputs["result"]
    decision, rows = result["decision"], result["rows"]
    _require(isinstance(decision, dict), "Expected a decision with energy costs")
    reported = decision.get("missing_scenario_ids", [])
    _require(isinstance(reported, list) and len(reported) == len(missing)
             and set(reported) == set(missing)
             and (decision.get("status") == "incomplete") == bool(missing), "Incorrect scenario coverage")
    costs = decision.get("costs")
    _require(decision.get("cost_unit", "J") == "J", "Expected energy in joules")
    _fields(costs, plans.keys(), "energy costs")
    energy = {}
    for name, plan in plans.items():
        energy[name] = fsum(p * raw["dt_s"] for p in plan["power_W"])
        _same(costs[name], energy[name], f"energy for {name}")

    _require(isinstance(rows, list) and len(rows) == len(plans) * len(scenarios), "Incorrect row count")
    seen, balances = set(), []
    for row in rows:
        plan, scenario = row["plan"], row["scenario"]
        _require(plan in plans and scenario in scenarios and (plan, scenario) not in seen,
                 "Unknown or repeated plan/scenario pair")
        seen.add((plan, scenario))
        temperatures = _check_coordinates(row, raw, inputs["constraints"])
        balance = _balance(raw, temperatures, plans[plan]["power_W"], scenarios[scenario]["ambient_temperature_K"])
        balances.append({"plan": plan, "scenario": scenario, **balance})
    return {
        "verdict": "pass", "model_scope": list(_CONDITIONS),
        "status": "incomplete" if missing else "complete", "missing_scenario_ids": missing,
        "energy_J": energy, "balances": balances,
    }


def account(inputs, parameters):
    """Verify the supplied rows and report heat flows. Status describes coverage only.

    A pass means mathematical agreement with the closed-form model and energy
    balance within model_scope. It does not establish physical applicability,
    compliance with temperature limits, or the choice of a feasible plan.

    Positive loss means heat flowed out of the node. A negative value means the
    surroundings heated the node. Invalid accounting raises ValueError.
    """
    try:
        return _audit(inputs, parameters)
    except (KeyError, TypeError, ArithmeticError) as error:
        raise ValueError(f"Invalid thermal accounting data: {error}") from error


def check(inputs, parameters):
    """Check all supplied thermal calculations, including an honest incomplete study."""
    try:
        account(inputs, parameters)
        return True
    except ValueError:
        return False
