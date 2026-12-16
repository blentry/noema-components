"""Check reservoir continuity, bounds, precipitation, evaporation, and overflow."""

from __future__ import annotations

import math
from typing import Any


def check(outputs: dict[str, Any], parameters: dict[str, Any]) -> bool:
    try:
        request, result = outputs["request"], outputs["result"]
        reservoir = request["reservoir"]
        dt_seconds = float(request["interval_hours"]) * 3600
        dt_days = float(request["interval_hours"]) / 24
        inflow = request["inflow_m3_s"]
        count = len(inflow)
        release = request.get("release_m3_s", [0] * count)
        withdrawal = request.get("withdrawal_m3_s", [0] * count)
        rain = request.get("precipitation_mm_day", [0] * count)
        evap = request.get("evaporation_mm_day", [0] * count)
        storage = result["storage_m3"]
        rain_volume = result["precipitation_volume_m3"]
        evap_volume = result["evaporation_volume_m3"]
        spill = result["spill_volume_m3"]
        residual = result["balance_residual_m3"]
        if (
            not all(
                len(values) == count
                for values in (
                    release,
                    withdrawal,
                    rain,
                    evap,
                    rain_volume,
                    evap_volume,
                    spill,
                    residual,
                )
            )
            or len(storage) != count + 1
        ):
            return False
        minimum = float(reservoir.get("minimum_storage_m3", 0))
        capacity = float(reservoir["capacity_m3"])
        area = float(reservoir["surface_area_m2"])
        initial = float(reservoir["initial_storage_m3"])
        atol = float(parameters.get("atol", 1e-7))
        rtol = float(parameters.get("rtol", 1e-10))
        if not math.isclose(storage[0], initial, abs_tol=atol, rel_tol=rtol):
            return False
        for i in range(count):
            p_volume = rain[i] / 1000 * area * dt_days
            e_volume = evap[i] / 1000 * area * dt_days
            if not math.isclose(rain_volume[i], p_volume, abs_tol=atol, rel_tol=rtol):
                return False
            if not math.isclose(evap_volume[i], e_volume, abs_tol=atol, rel_tol=rtol):
                return False
            expected = (
                storage[i]
                + (inflow[i] - release[i] - withdrawal[i]) * dt_seconds
                + p_volume
                - e_volume
                - spill[i]
            )
            expected_spill = max(
                0.0,
                storage[i]
                + (inflow[i] - release[i] - withdrawal[i]) * dt_seconds
                + p_volume
                - e_volume
                - capacity,
            )
            if not math.isclose(spill[i], expected_spill, abs_tol=atol, rel_tol=rtol):
                return False
            if not math.isclose(storage[i + 1], expected, abs_tol=atol, rel_tol=rtol):
                return False
            if (
                not minimum - atol <= storage[i + 1] <= capacity + atol
                or spill[i] < -atol
            ):
                return False
            if not math.isclose(residual[i], 0.0, abs_tol=atol, rel_tol=rtol):
                return False
        return True
    except (KeyError, TypeError, ValueError, IndexError, OverflowError):
        return False
