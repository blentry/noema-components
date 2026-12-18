"""Closed-form reference for the accumulation questions (standard library only)."""

import argparse
from decimal import Decimal, localcontext
import json
from pathlib import Path


ABS_TOL = 2e-9
REL_TOL = 2e-8
ZERO = Decimal(0)
ONE = Decimal(1)


def read_json(path):
    def object_pairs(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("Duplicate JSON object key")
        return result

    def reject_constant(value):
        raise ValueError(f"Invalid JSON number: {value}")

    return json.loads(
        Path(path).read_text(),
        parse_float=Decimal,
        parse_constant=reject_constant,
        object_pairs_hook=object_pairs,
    )


def number(value):
    if type(value) not in (int, Decimal) or not Decimal(value).is_finite():
        raise ValueError("Expected a finite JSON number")
    return Decimal(value)


def outward(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, dict):
        return {key: outward(item) for key, item in value.items()}
    if isinstance(value, list):
        return [outward(item) for item in value]
    return value


def rotor(inputs):
    model, sequence = inputs["model"], inputs["sequence"]
    [[a00, a01], [a10, a11]] = model["A"]
    channels = {entry["name"]: entry for entry in model["channels"]}
    h = number(model["dt_s"])
    if (
        [a00, a01, a10] != [0, 1, 0]
        or h <= 0
        or h != sequence["dt_s"]
        or model["hold"] != "zoh"
        or sequence["hold"] != "zoh"
        or model["state_units"] != ["rad", "rad/s"]
        or sequence["state_units"] != ["rad", "rad/s"]
        or set(channels) != {"load", "current"}
        or len(channels) != len(model["channels"])
        or sequence["channel_units"] != {"load": "N m", "current": "A"}
        or any(
            channel["column"][0] != 0 or channel["unit"] != sequence["channel_units"][name]
            for name, channel in channels.items()
        )
    ):
        raise ValueError("Unsupported rotor model or sequence")
    damping = -number(a11)
    p, v = map(number, sequence["initial"])
    states = [{"step": 0, "time_s": ZERO, "p_rad": p, "v_rad_s": v}]
    for step, sample in enumerate(sequence["samples"], 1):
        if sample.keys() != channels.keys():
            raise ValueError("A sample must supply each named channel exactly once")
        forcing = sum(number(channel["column"][1]) * number(sample[name])
                      for name, channel in channels.items())
        v_next, displacement = held_decay(v, forcing, damping, h)
        p, v = p + displacement, v_next
        states.append({"step": step, "time_s": step * h, "p_rad": p, "v_rad_s": v})

    start = inputs["window"]["start_step"]
    end = inputs["window"]["end_step"]
    if type(start) is not int or type(end) is not int or not 0 <= start <= end < len(states):
        raise ValueError("Invalid inclusive state window")
    peak = max(states[start:end + 1], key=lambda state: state["v_rad_s"])
    limit = number(inputs["max_velocity_rad_s"])
    return {
        "verdict": "pass" if peak["v_rad_s"] <= limit else "fail",
        "peak_step": peak["step"],
        "peak_velocity_rad_s": peak["v_rad_s"],
        "margin_rad_s": limit - peak["v_rad_s"],
        "states": states,
    }


def held_decay(initial, forcing, decay, h):
    """Return endpoint and integral for x' = forcing - decay*x."""
    if decay == 0:
        return initial + forcing * h, initial * h + forcing * h * h / 2
    equilibrium = forcing / decay
    fraction = ONE - (-decay * h).exp()
    return (
        initial + (equilibrium - initial) * fraction,
        equilibrium * h + (initial - equilibrium) * fraction / decay,
    )


def thermal(model, scenario, power, constraints):
    c = number(model["Cth_J_per_K"])
    g = number(model["G_W_per_K"])
    if c <= 0 or g < 0:
        raise ValueError("Invalid thermal coefficients")
    h = number(model["dt_s"])
    ambient = number(scenario["ambient_temperature_K"])
    initial = number(model["initial_temperature_K"])
    states, balances = [initial], []
    for rate in power:
        previous = states[-1]
        theta, integral = held_decay(previous - ambient, rate / c, g / c, h)
        temperature = ambient + theta
        stored, supplied, lost = c * (temperature - previous), rate * h, g * integral
        states.append(temperature)
        balances.append({"heat_in_J": supplied, "heat_loss_J": lost,
                         "stored_heat_change_J": stored})
    peak, terminal = max(states), states[-1]
    violations = []
    if peak > number(constraints["max_sample_temperature_K"]):
        violations.append("max_sample_temperature_K")
    if terminal < number(constraints["min_terminal_temperature_K"]):
        violations.append("min_terminal_temperature_K")
    return {
        "temperature_K": states, "peak_temperature_K": peak,
        "terminal_temperature_K": terminal, "balances": balances,
        "violations": violations, "feasible": not violations,
    }


def tank_values(total, difference):
    return [(total + difference) / 2, (total - difference) / 2]


def water(model, scenario, pump, constraints):
    k = number(model["k_per_s"])
    q = number(scenario["demand_rate_m3_per_s"])
    if k < 0 or q < 0:
        raise ValueError("Invalid transfer coefficient or demand")
    h = number(model["dt_s"])
    v1, v2 = number(model["initial_V1_m3"]), number(model["initial_V2_m3"])
    states, balances, interior = [[v1, v2]], [], []
    total, difference = v1 + v2, v1 - v2
    for step, rate in enumerate(pump, 1):
        slope = rate - q
        next_difference, integral = held_decay(difference, rate + q, 2 * k, h)
        if k and min(difference, next_difference) != max(difference, next_difference):
            equilibrium = (rate + q) / (2 * k)
            # Each derivative can vanish at most once within a held interval.
            for tank, turning_difference in ((1, rate / k), (2, q / k)):
                if min(difference, next_difference) < turning_difference < max(difference, next_difference):
                    fraction = (turning_difference - equilibrium) / (difference - equilibrium)
                    offset = -fraction.ln() / (2 * k)
                    volume = tank_values(total + slope * offset, turning_difference)[tank - 1]
                    interior.append({"tank": tank, "segment": step,
                                     "time_s": (step - 1) * h + offset, "volume_m3": volume})
        total += slope * h
        difference = next_difference
        states.append(tank_values(total, difference))
        balances.append({"pump_in_m3": rate * h, "demand_out_m3": q * h,
                         "transfer_1_to_2_m3": k * integral})

    violations = []
    bounds = []
    for tank in (1, 2):
        volumes = [state[tank - 1] for state in states]
        volumes.extend(event["volume_m3"] for event in interior if event["tank"] == tank)
        low, high = min(volumes), max(volumes)
        bounds.append({"min_m3": low, "max_m3": high})
        if low < 0:
            violations.append(f"nonnegative_V{tank}")
        upper = f"max_V{tank}_m3"
        if high > number(constraints[upper]):
            violations.append(upper)
    terminal = states[-1][1]
    if terminal < number(constraints["min_terminal_V2_m3"]):
        violations.append("min_terminal_V2_m3")
    return {
        "volumes_m3": states, "bounds_m3": bounds, "interior_extrema": interior,
        "terminal_V2_m3": terminal, "balances": balances, "violations": violations,
        "feasible": not violations,
    }


def compare(inputs, stage):
    model = inputs["model"]
    steps = model["steps"]
    h = number(model["dt_s"])
    expected = inputs["expected_scenario_ids"]
    supplied = inputs["scenarios"]
    if (
        not isinstance(expected, list) or not expected
        or any(not isinstance(name, str) or not name for name in expected)
        or len(set(expected)) != len(expected)
        or set(supplied) - set(expected)
        or type(steps) is not int or steps <= 0 or h <= 0
        or not inputs["plans"]
    ):
        raise ValueError("Invalid plan or scenario roster")
    missing = sorted(set(expected) - set(supplied))
    operation, profile, unit = (
        (thermal, "power_W", "J") if stage == "B"
        else (water, "pump_rate_m3_per_s", "m3")
    )
    rows = {}
    for plan_id, plan in sorted(inputs["plans"].items()):
        rates = [number(value) for value in plan[profile]]
        if len(rates) != steps or any(rate < 0 for rate in rates):
            raise ValueError("Invalid held profile")
        scenarios = {
            scenario_id: operation(model, scenario, rates, inputs["constraints"])
            for scenario_id, scenario in sorted(supplied.items())
        }
        if any(not result["feasible"] for result in scenarios.values()):
            feasible = False
        elif missing:
            feasible = None
        else:
            feasible = True
        rows[plan_id] = {"objective": sum(rates) * h, "feasible": feasible, "scenarios": scenarios}

    feasible_costs = [row["objective"] for row in rows.values() if row["feasible"] is True]
    minimum = min(feasible_costs, default=None)
    return {
        "status": "incomplete" if missing else "infeasible" if minimum is None else "optimal",
        "missing_scenario_ids": missing,
        "optimal_plan_ids": [
            name for name, row in rows.items()
            if row["feasible"] is True and row["objective"] == minimum
        ],
        "optimal_objective": minimum,
        "objective_unit": unit,
        "plans": rows,
    }


def evaluate(fixture):
    stage = fixture["stage"]
    with localcontext() as context:
        context.prec = 60
        if stage == "A":
            result = rotor(fixture["inputs"])
        elif stage in ("B", "C"):
            result = compare(fixture["inputs"], stage)
        else:
            raise ValueError(f"Unknown stage: {stage}")
        return outward({"id": fixture["id"], "stage": stage, **result})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    fixture = read_json(parser.parse_args().fixture)
    print(json.dumps(evaluate(fixture), indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
