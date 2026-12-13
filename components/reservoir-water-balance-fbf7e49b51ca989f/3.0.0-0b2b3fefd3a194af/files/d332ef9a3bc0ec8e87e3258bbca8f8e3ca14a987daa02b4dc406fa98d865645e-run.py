"""Discrete reservoir continuity accounting with capacity overflow."""

from __future__ import annotations

import math
from typing import Any

SECONDS_PER_HOUR = 3600.0
HOURS_PER_DAY = 24.0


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


def _series(request: dict[str, Any], name: str, count: int) -> list[float]:
    values = request.get(name, [0.0] * count)
    if not isinstance(values, list) or len(values) != count:
        raise ValueError(f"{name} must have {count} entries")
    return [
        _number(value, f"{name}[{index}]", minimum=0)
        for index, value in enumerate(values)
    ]


def run(inputs: dict[str, Any], parameters: dict[str, Any]) -> dict[str, Any]:
    del parameters
    if (
        not isinstance(inputs, dict)
        or set(inputs) != {"request"}
        or not isinstance(inputs["request"], dict)
    ):
        raise ValueError("inputs must contain only the request object")
    request = inputs["request"]
    reservoir = request.get("reservoir")
    if not isinstance(reservoir, dict):
        raise TypeError("reservoir must be an object")
    interval_hours = _number(
        request.get("interval_hours"), "interval_hours", minimum=1e-12
    )
    if not isinstance(request.get("inflow_m3_s"), list) or not request["inflow_m3_s"]:
        raise ValueError("inflow_m3_s must be a non-empty list")
    count = len(request["inflow_m3_s"])
    inflow = _series(request, "inflow_m3_s", count)
    release = _series(request, "release_m3_s", count)
    withdrawal = _series(request, "withdrawal_m3_s", count)
    precipitation = _series(request, "precipitation_mm_day", count)
    evaporation = _series(request, "evaporation_mm_day", count)
    capacity = _number(
        reservoir.get("capacity_m3"), "reservoir.capacity_m3", minimum=1e-12
    )
    minimum = _number(
        reservoir.get("minimum_storage_m3", 0.0),
        "reservoir.minimum_storage_m3",
        minimum=0,
    )
    initial = _number(
        reservoir.get("initial_storage_m3"),
        "reservoir.initial_storage_m3",
        minimum=minimum,
    )
    area = _number(
        reservoir.get("surface_area_m2"), "reservoir.surface_area_m2", minimum=0
    )
    if not minimum <= initial <= capacity:
        raise ValueError("initial storage must lie within minimum and capacity")

    interval_seconds = interval_hours * SECONDS_PER_HOUR
    interval_days = interval_hours / HOURS_PER_DAY
    storage = [initial]
    precipitation_volumes: list[float] = []
    evaporation_volumes: list[float] = []
    spill_volumes: list[float] = []
    balance_residuals: list[float] = []
    for index in range(count):
        p_volume = precipitation[index] / 1000 * area * interval_days
        e_volume = evaporation[index] / 1000 * area * interval_days
        unconstrained = (
            storage[-1]
            + (inflow[index] - release[index] - withdrawal[index]) * interval_seconds
            + p_volume
            - e_volume
        )
        if unconstrained < minimum - 1e-9:
            raise ValueError(f"water plan violates minimum storage at interval {index}")
        spill = max(0.0, unconstrained - capacity)
        ending = unconstrained - spill
        residual = (
            storage[-1]
            + (inflow[index] - release[index] - withdrawal[index]) * interval_seconds
            + p_volume
            - e_volume
            - spill
            - ending
        )
        storage.append(ending)
        precipitation_volumes.append(p_volume)
        evaporation_volumes.append(e_volume)
        spill_volumes.append(spill)
        balance_residuals.append(residual)
    return {
        "result": {
            "storage_m3": storage,
            "precipitation_volume_m3": precipitation_volumes,
            "evaporation_volume_m3": evaporation_volumes,
            "spill_volume_m3": spill_volumes,
            "balance_residual_m3": balance_residuals,
        }
    }
