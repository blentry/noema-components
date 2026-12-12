"""Independent equation and boundary checks for battery-dispatch outputs."""

from __future__ import annotations

import math
from typing import Any


def _close(left: float, right: float, atol: float, rtol: float) -> bool:
    return math.isclose(left, right, abs_tol=atol, rel_tol=rtol)


def check(outputs: dict[str, Any], parameters: dict[str, Any]) -> bool:
    try:
        request = outputs["request"]
        result = outputs["result"]
        battery = request["battery"]
        duration = float(request["interval_hours"])
        load = request["load_kw"]
        generation = request["generation_kw"]
        buy = request["buy_price_per_kwh"]
        sell = request["sell_price_per_kwh"]
        charge = result["charge_kw"]
        discharge = result["discharge_kw"]
        battery_p = result["battery_p_kw"]
        soc = result["soc_kwh"]
        grid_import = result["grid_import_kw"]
        grid_export = result["grid_export_kw"]
        grid_p = result["grid_p_kw"]
        atol = float(parameters.get("atol", 1e-8))
        rtol = float(parameters.get("rtol", 1e-8))
        count = len(load)
        if not all(
            len(values) == count
            for values in (
                generation,
                buy,
                sell,
                charge,
                discharge,
                battery_p,
                grid_import,
                grid_export,
                grid_p,
            )
        ):
            return False
        if len(soc) != count + 1 or result["interval_hours"] != duration:
            return False
        minimum = float(battery["minimum_soc_kwh"])
        maximum = float(battery["maximum_soc_kwh"])
        eta_charge = float(battery["charge_efficiency"])
        eta_discharge = float(battery["discharge_efficiency"])
        dt = duration
        for index in range(count):
            if (
                charge[index] < -atol
                or charge[index] > battery["charge_limit_kw"] + atol
            ):
                return False
            if (
                discharge[index] < -atol
                or discharge[index] > battery["discharge_limit_kw"] + atol
            ):
                return False
            if charge[index] > atol and discharge[index] > atol:
                return False
            if grid_import[index] < -atol or grid_export[index] < -atol:
                return False
            if not _close(
                battery_p[index], discharge[index] - charge[index], atol, rtol
            ):
                return False
            if not _close(
                grid_p[index], grid_import[index] - grid_export[index], atol, rtol
            ):
                return False
            if not _close(
                grid_p[index] + battery_p[index] + generation[index],
                load[index],
                atol,
                rtol,
            ):
                return False
            expected_soc = (
                soc[index]
                + eta_charge * charge[index] * dt
                - discharge[index] * dt / eta_discharge
            )
            if not _close(soc[index + 1], expected_soc, atol, rtol):
                return False
            if not minimum - atol <= soc[index] <= maximum + atol:
                return False
        if not minimum - atol <= soc[-1] <= maximum + atol:
            return False
        if not _close(soc[0], battery["initial_soc_kwh"], atol, rtol):
            return False
        if not _close(soc[-1], battery["terminal_soc_kwh"], atol, rtol):
            return False
        expected_cost = sum(
            (grid_import[i] * buy[i] - grid_export[i] * sell[i]) * dt
            for i in range(count)
        )
        return _close(float(result["net_cost"]), expected_cost, atol, rtol)
    except (KeyError, TypeError, ValueError, IndexError, OverflowError):
        return False
