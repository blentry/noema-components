"""Offline longitudinal train running-time model, using only the Python stdlib."""

from __future__ import annotations

import math

GRAVITY_MPS2 = 9.80665


def _number(value, name, *, minimum=None, strict=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    if minimum is not None and (value <= minimum if strict else value < minimum):
        relation = "greater than" if strict else "at least"
        raise ValueError(f"{name} must be {relation} {minimum}")
    return value


def _validate_request(request):
    if not isinstance(request, dict):
        raise ValueError("inputs.request must be an object")

    train = request.get("train")
    route = request.get("route")
    if not isinstance(train, dict) or not isinstance(route, list) or not route:
        raise ValueError("request requires a train object and a non-empty route")

    mass = _number(train.get("mass_kg"), "train.mass_kg", minimum=0, strict=True)
    tractive_force = _number(
        train.get("max_tractive_effort_N"),
        "train.max_tractive_effort_N",
        minimum=0,
        strict=True,
    )
    max_power = _number(
        train.get("max_tractive_power_W"),
        "train.max_tractive_power_W",
        minimum=0,
        strict=True,
    )
    brake_force = _number(
        train.get("max_brake_force_N"),
        "train.max_brake_force_N",
        minimum=0,
        strict=True,
    )
    resistance = train.get("davis_resistance_N")
    if not isinstance(resistance, dict):
        raise ValueError("train.davis_resistance_N must contain A, B, and C")
    davis = tuple(
        _number(resistance.get(key), f"train.davis_resistance_N.{key}", minimum=0)
        for key in ("A", "B", "C")
    )

    sections = []
    total_length = 0.0
    for index, section in enumerate(route):
        if not isinstance(section, dict):
            raise ValueError(f"route[{index}] must be an object")
        length = _number(section.get("length_m"), f"route[{index}].length_m", minimum=0, strict=True)
        grade = _number(section.get("grade"), f"route[{index}].grade")
        limit = _number(section.get("speed_limit_mps"), f"route[{index}].speed_limit_mps", minimum=0, strict=True)
        section_id = section.get("id", f"section-{index + 1}")
        if not isinstance(section_id, str) or not section_id:
            raise ValueError(f"route[{index}].id must be a non-empty string")
        sections.append({"id": section_id, "length_m": length, "grade": grade, "speed_limit_mps": limit})
        total_length += length

    initial_speed = _number(request.get("initial_speed_mps", 0), "initial_speed_mps", minimum=0)
    terminal_speed = _number(request.get("terminal_speed_mps", 0), "terminal_speed_mps", minimum=0)
    step = _number(request.get("step_m", 5), "step_m", minimum=0, strict=True)
    if total_length / step > 200_000:
        raise ValueError("route resolution exceeds 200,000 spatial cells")
    route_limit = min(section["speed_limit_mps"] for section in sections)
    if initial_speed > route_limit:
        raise ValueError("initial speed exceeds the route speed limit")
    if terminal_speed > route_limit:
        raise ValueError("terminal speed exceeds the route speed limit")
    if initial_speed > sections[0]["speed_limit_mps"]:
        raise ValueError("initial speed exceeds the first section speed limit")
    if terminal_speed > sections[-1]["speed_limit_mps"]:
        raise ValueError("terminal speed exceeds the final section speed limit")

    return {
        "train": {
            "mass_kg": mass,
            "max_tractive_effort_N": tractive_force,
            "max_tractive_power_W": max_power,
            "max_brake_force_N": brake_force,
            "davis": davis,
        },
        "route": sections,
        "initial_speed_mps": initial_speed,
        "terminal_speed_mps": terminal_speed,
        "step_m": step,
        "total_length_m": total_length,
    }


def _resistance(speed_mps, davis):
    a, b, c = davis
    return a + b * speed_mps + c * speed_mps * speed_mps


def _available_traction(speed_mps, train):
    force_limit = train["max_tractive_effort_N"]
    power_limit = train["max_tractive_power_W"]
    if speed_mps <= 1e-9:
        return force_limit
    return min(force_limit, power_limit / speed_mps)


def _make_cells(route, step_m):
    cells = []
    for section_index, section in enumerate(route):
        count = max(1, math.ceil(section["length_m"] / step_m))
        cell_length = section["length_m"] / count
        for _ in range(count):
            cells.append({
                "section_index": section_index,
                "length_m": cell_length,
                "grade": section["grade"],
                "speed_limit_mps": section["speed_limit_mps"],
            })
    return cells


def _braking_safe(start_speed, end_speed, cell, train):
    midpoint_speed = 0.5 * (start_speed + end_speed)
    deceleration = (
        train["max_brake_force_N"]
        + _resistance(midpoint_speed, train["davis"])
        + train["mass_kg"] * GRAVITY_MPS2 * cell["grade"]
    ) / train["mass_kg"]
    if deceleration <= 0:
        return False
    available_drop = 2.0 * deceleration * cell["length_m"]
    return start_speed * start_speed - end_speed * end_speed <= available_drop + 1e-10


def _driving_reachable(start_speed, end_speed, cell, train):
    midpoint_speed = 0.5 * (start_speed + end_speed)
    net_acceleration = (
        _available_traction(midpoint_speed, train)
        - _resistance(midpoint_speed, train["davis"])
        - train["mass_kg"] * GRAVITY_MPS2 * cell["grade"]
    ) / train["mass_kg"]
    speed_square_change = end_speed * end_speed - start_speed * start_speed
    return speed_square_change <= 2.0 * net_acceleration * cell["length_m"] + 1e-10


def _backward_speed_envelope(cells, node_limits, terminal_speed, train):
    envelope = list(node_limits)
    envelope[-1] = terminal_speed
    for index in range(len(cells) - 1, -1, -1):
        end_speed = envelope[index + 1]
        high_speed = envelope[index]
        if _braking_safe(high_speed, end_speed, cells[index], train):
            continue
        low_speed = end_speed
        if low_speed > high_speed:
            raise ValueError("terminal constraint conflicts with a route speed limit")
        for _ in range(60):
            candidate = 0.5 * (low_speed + high_speed)
            if _braking_safe(candidate, end_speed, cells[index], train):
                low_speed = candidate
            else:
                high_speed = candidate
        envelope[index] = low_speed
    return envelope


def _maximum_reachable_speed(start_speed, cap_speed, cell, train):
    if _driving_reachable(start_speed, cap_speed, cell, train):
        return cap_speed
    low_speed = 0.0
    high_speed = cap_speed
    if not _driving_reachable(start_speed, low_speed, cell, train):
        raise ValueError("train cannot traverse a route cell with the available traction")
    for _ in range(60):
        candidate = 0.5 * (low_speed + high_speed)
        if _driving_reachable(start_speed, candidate, cell, train):
            low_speed = candidate
        else:
            high_speed = candidate
    return low_speed


def run(inputs, parameters):
    """Return a deterministic distance-domain speed profile and running-time result."""
    if not isinstance(inputs, dict) or set(inputs) != {"request"}:
        raise ValueError("inputs must contain exactly one object named request")
    request = _validate_request(inputs["request"])
    train = request["train"]
    route = request["route"]
    cells = _make_cells(route, request["step_m"])

    node_limits = [cells[0]["speed_limit_mps"]]
    for index in range(1, len(cells)):
        node_limits.append(min(cells[index - 1]["speed_limit_mps"], cells[index]["speed_limit_mps"]))
    node_limits.append(cells[-1]["speed_limit_mps"])
    if request["initial_speed_mps"] > node_limits[0] or request["terminal_speed_mps"] > node_limits[-1]:
        raise ValueError("boundary speed exceeds its node speed limit")

    envelope = _backward_speed_envelope(
        cells, node_limits, request["terminal_speed_mps"], train
    )
    speeds = [request["initial_speed_mps"]]
    if speeds[0] > envelope[0] + 1e-8:
        raise ValueError("initial speed cannot meet the downstream braking constraints")

    for index, cell in enumerate(cells):
        target_speed = envelope[index + 1]
        if target_speed < speeds[-1]:
            next_speed = target_speed
        else:
            next_speed = _maximum_reachable_speed(speeds[-1], target_speed, cell, train)
        if not _braking_safe(speeds[-1], next_speed, cell, train):
            raise ValueError("speed envelope requires more than the available service braking")
        speeds.append(next_speed)

    cumulative_distance = [0.0]
    section_times = [0.0 for _ in route]
    section_energy_j = [0.0 for _ in route]
    total_time = 0.0
    total_energy_j = 0.0
    for index, cell in enumerate(cells):
        start_speed = speeds[index]
        end_speed = speeds[index + 1]
        speed_sum = start_speed + end_speed
        if speed_sum <= 1e-12:
            raise ValueError("train stops before completing the route")
        cell_time = 2.0 * cell["length_m"] / speed_sum
        acceleration = (end_speed * end_speed - start_speed * start_speed) / (2.0 * cell["length_m"])
        midpoint_speed = 0.5 * speed_sum
        required_tractive_force = (
            train["mass_kg"] * acceleration
            + _resistance(midpoint_speed, train["davis"])
            + train["mass_kg"] * GRAVITY_MPS2 * cell["grade"]
        )
        if required_tractive_force >= 0:
            tractive_force = required_tractive_force
            brake_force = 0.0
            if tractive_force > _available_traction(midpoint_speed, train) + 1e-5:
                raise ValueError("computed speed step exceeds the traction envelope")
        else:
            tractive_force = 0.0
            brake_force = -required_tractive_force
            if brake_force > train["max_brake_force_N"] + 1e-5:
                raise ValueError("computed speed step exceeds the brake-force limit")
        work_j = tractive_force * cell["length_m"]
        section_index = cell["section_index"]
        section_times[section_index] += cell_time
        section_energy_j[section_index] += work_j
        total_time += cell_time
        total_energy_j += work_j
        cumulative_distance.append(cumulative_distance[-1] + cell["length_m"])

    profile = [
        {"distance_m": distance, "speed_mps": speed}
        for distance, speed in zip(cumulative_distance, speeds)
    ]
    result = {
        "distance_m": request["total_length_m"],
        "running_time_s": total_time,
        "running_time_min": total_time / 60.0,
        "peak_speed_mps": max(speeds),
        "wheel_traction_energy_Wh": total_energy_j / 3600.0,
        "section_results": [
            {
                "id": section["id"],
                "running_time_s": section_times[index],
                "wheel_traction_energy_Wh": section_energy_j[index] / 3600.0,
            }
            for index, section in enumerate(route)
        ],
        "speed_profile": profile,
        "model": {
            "method": "distance-domain speed envelope with midpoint Davis resistance",
            "spatial_cells": len(cells),
            "input_step_m": request["step_m"],
        },
    }
    return {"result": result}
