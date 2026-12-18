"""Build canonical submission-shaped references from the independent oracle."""

from decimal import Decimal


def window(name, series, start, end, *, low=None, high=None):
    indices = range(start, end + 1)
    minimum = min(indices, key=series.__getitem__)
    maximum = max(indices, key=series.__getitem__)
    first = next((
        index for index in indices
        if (low is not None and series[index] < low)
        or (high is not None and series[index] > high)
    ), None)
    return {
        "id": name, "min_value": series[minimum], "min_step": minimum,
        "max_value": series[maximum], "max_step": maximum, "first_violation": first,
        "verdict": "pass" if first is None else "fail",
    }


def report(windows):
    return {
        "verdict": "pass" if all(row["verdict"] == "pass" for row in windows) else "fail",
        "windows": windows,
    }


def result_for(fixture, calculation):
    stage, inputs = fixture["stage"], fixture["inputs"]
    if stage == "A":
        states = calculation["states"]
        bounds = inputs["window"]
        velocity = [state["v_rad_s"] for state in states]
        windows = [window("velocity", velocity, bounds["start_step"], bounds["end_step"],
                          high=float(inputs["max_velocity_rad_s"]))]
        return {
            "trajectory": {
                "dt_s": float(inputs["sequence"]["dt_s"]),
                "state_units": inputs["sequence"]["state_units"],
                "states": [[state["p_rad"], state["v_rad_s"]] for state in states],
            },
            "report": report(windows),
        }

    constraints = inputs["constraints"]
    end = inputs["model"]["steps"]
    h = float(inputs["model"]["dt_s"])
    rows = []
    for plan_id, plan in calculation["plans"].items():
        for scenario_id, scenario in plan["scenarios"].items():
            if stage == "B":
                temperatures = scenario["temperature_K"]
                states = [[value] for value in temperatures]
                units = ["K"]
                windows = [
                    window("temperature", temperatures, 0, end,
                           high=float(constraints["max_sample_temperature_K"])),
                    window("terminal", temperatures, end, end,
                           low=float(constraints["min_terminal_temperature_K"])),
                ]
            else:
                v1, v2 = zip(*scenario["volumes_m3"])
                states = scenario["volumes_m3"]
                units = ["m3", "m3"]
                windows = [
                    window("V1", v1, 0, end, low=0, high=float(constraints["max_V1_m3"])),
                    window("V2", v2, 0, end, low=0, high=float(constraints["max_V2_m3"])),
                    window("terminal", v2, end, end, low=float(constraints["min_terminal_V2_m3"])),
                ]
            row_report = report(windows)
            if stage == "C":
                failed = [w["first_violation"] for w in windows[:2] if w["first_violation"] is not None]
                if failed:
                    row_report["physical_terminal_supported"] = False
                    row_report["first_sampled_bound_violation"] = min(failed)
            rows.append({"plan": plan_id, "scenario": scenario_id,
                         "trajectory": {"dt_s": h, "state_units": units, "states": states},
                         "report": row_report})
    frontier = calculation["optimal_plan_ids"]
    selected = frontier[0] if len(frontier) == 1 else None
    status = calculation["status"]
    if status == "optimal":
        status = "selected" if selected is not None else "tie"
    return {
        "rows": rows,
        "decision": {
            "status": status, "selected": selected, "frontier": frontier,
            "costs": {name: plan["objective"] for name, plan in calculation["plans"].items()},
            "missing_scenario_ids": calculation["missing_scenario_ids"],
        },
    }


def number_like(value):
    return type(value) in (int, float, Decimal)
