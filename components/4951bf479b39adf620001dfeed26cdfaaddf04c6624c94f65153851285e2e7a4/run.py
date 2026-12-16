"""Limit a battery inverter P/Q request to static nameplate capability."""

from __future__ import annotations

import math
from typing import Any


def _number(value: Any, name: str, *, minimum: float | None = None) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(float(value))
    ):
        raise ValueError(f"{name} must be a finite number")
    number = float(value)
    if minimum is not None and number < minimum:
        raise ValueError(f"{name} must be at least {minimum}")
    return number


def _profile(value: Any, count: int, name: str) -> list[float]:
    values = value if isinstance(value, list) else [value] * count
    if len(values) != count:
        raise ValueError(f"{name} must be scalar or have {count} entries")
    return [_number(item, f"{name}[{index}]") for index, item in enumerate(values)]


def run(inputs: dict[str, Any], parameters: dict[str, Any]) -> dict[str, Any]:
    if (
        not isinstance(inputs, dict)
        or set(inputs) != {"request"}
        or not isinstance(inputs["request"], dict)
    ):
        raise ValueError("inputs must contain only the request object")
    request = inputs["request"]
    inverter = request.get("inverter")
    if not isinstance(inverter, dict):
        raise TypeError("inverter must be an object")
    p_requested = request.get("battery_p_kw")
    if not isinstance(p_requested, list) or not p_requested:
        raise ValueError("battery_p_kw must be a non-empty list")
    count = len(p_requested)
    p_requested = [
        _number(value, f"battery_p_kw[{i}]") for i, value in enumerate(p_requested)
    ]
    q_requested = _profile(request.get("q_command_kvar", 0.0), count, "q_command_kvar")
    s_rated = _number(
        inverter.get("s_rated_kva"), "inverter.s_rated_kva", minimum=1e-12
    )
    charge_limit = _number(
        inverter.get("charge_limit_kw"), "inverter.charge_limit_kw", minimum=0
    )
    discharge_limit = _number(
        inverter.get("discharge_limit_kw"), "inverter.discharge_limit_kw", minimum=0
    )
    q_inject_limit = _number(
        inverter.get("q_inject_limit_kvar", s_rated),
        "inverter.q_inject_limit_kvar",
        minimum=0,
    )
    q_absorb_limit = _number(
        inverter.get("q_absorb_limit_kvar", s_rated),
        "inverter.q_absorb_limit_kvar",
        minimum=0,
    )
    priority = request.get("priority", parameters.get("priority", "active"))
    if priority not in ("active", "reactive"):
        raise ValueError("parameters.priority must be 'active' or 'reactive'")

    p_actual: list[float] = []
    q_actual: list[float] = []
    for p_command, q_command in zip(p_requested, q_requested):
        p_min = -charge_limit
        p_max = discharge_limit
        q_min = -q_absorb_limit
        q_max = q_inject_limit
        if priority == "active":
            p = min(max(p_command, max(p_min, -s_rated)), min(p_max, s_rated))
            q_capability = math.sqrt(max(0.0, s_rated * s_rated - p * p))
            q = min(max(q_command, max(q_min, -q_capability)), min(q_max, q_capability))
        else:
            q = min(max(q_command, max(q_min, -s_rated)), min(q_max, s_rated))
            p_capability = math.sqrt(max(0.0, s_rated * s_rated - q * q))
            p = min(max(p_command, max(p_min, -p_capability)), min(p_max, p_capability))
        p_actual.append(p)
        q_actual.append(q)

    apparent = [math.hypot(p, q) for p, q in zip(p_actual, q_actual)]
    return {
        "result": {
            "battery_p_kw": p_actual,
            "battery_q_kvar": q_actual,
            "apparent_power_kva": apparent,
            "active_power_curtailed_kw": [
                max(0.0, abs(requested) - abs(actual))
                for requested, actual in zip(p_requested, p_actual)
            ],
            "reactive_power_limited_kvar": [
                max(0.0, abs(requested) - abs(actual))
                for requested, actual in zip(q_requested, q_actual)
            ],
        }
    }
