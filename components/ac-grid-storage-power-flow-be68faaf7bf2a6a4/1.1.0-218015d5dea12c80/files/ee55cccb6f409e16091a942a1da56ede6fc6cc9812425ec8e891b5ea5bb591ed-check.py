"""Check AC snapshot result structure and active-power accounting."""

from __future__ import annotations

import math
from typing import Any


def check(outputs: dict[str, Any], parameters: dict[str, Any]) -> bool:
    try:
        request = outputs["request"]
        result = outputs["result"]
        snapshots = result["snapshots"]
        schedule = request["storage_schedule"]["battery_p_kw"]
        schedule_q = request["storage_schedule"].get(
            "battery_q_kvar", [0.0] * len(schedule)
        )
        network = request["network"]
        buses = {bus["id"]: bus for bus in network["buses"]}
        loads = network.get("loads", [])
        lines = {line["id"]: line for line in network.get("lines", [])}
        atol = float(parameters.get("atol", 1e-8))
        rtol = float(parameters.get("rtol", 1e-6))
        if len(snapshots) != len(schedule) or len(schedule_q) != len(schedule):
            return False
        for index, snapshot in enumerate(snapshots):
            if snapshot["snapshot"] != index:
                return False
            if set(snapshot["bus_vm_pu"]) != set(buses) or set(
                snapshot["line_loading_percent"]
            ) != set(lines):
                return False
            for bus_id, voltage in snapshot["bus_vm_pu"].items():
                bus = buses[bus_id]
                if (
                    not math.isfinite(float(voltage))
                    or not float(bus.get("min_vm_pu", 0.0)) - atol
                    <= float(voltage)
                    <= float(bus.get("max_vm_pu", 2.0)) + atol
                ):
                    return False
            for loading in snapshot["line_loading_percent"].values():
                if not math.isfinite(float(loading)) or float(loading) < -atol:
                    return False
            for value in (
                snapshot["grid_p_mw"],
                snapshot["grid_q_mvar"],
                snapshot["storage_p_mw"],
                snapshot["storage_q_mvar"],
                snapshot["line_losses_mw"],
                snapshot["line_reactive_losses_mvar"],
            ):
                if not math.isfinite(float(value)):
                    return False
            if not math.isclose(
                snapshot["storage_p_mw"],
                float(schedule[index]) / 1000.0,
                abs_tol=atol,
                rel_tol=rtol,
            ):
                return False
            load_p = sum(
                float(
                    load["p_mw"]
                    if isinstance(load["p_mw"], (int, float))
                    else load["p_mw"][index]
                )
                for load in loads
            )
            accounted = (
                snapshot["grid_p_mw"]
                + snapshot["storage_p_mw"]
                - load_p
                - snapshot["line_losses_mw"]
            )
            if not math.isclose(accounted, 0.0, abs_tol=atol, rel_tol=rtol):
                return False
            load_q = sum(
                float(
                    load.get("q_mvar", 0.0)
                    if isinstance(load.get("q_mvar", 0.0), (int, float))
                    else load["q_mvar"][index]
                )
                for load in loads
            )
            expected_storage_q = float(schedule_q[index]) / 1000.0
            if not math.isclose(
                snapshot["storage_q_mvar"],
                expected_storage_q,
                abs_tol=atol,
                rel_tol=rtol,
            ):
                return False
            reactive_accounted = (
                snapshot["grid_q_mvar"]
                + snapshot["storage_q_mvar"]
                - load_q
                - snapshot["line_reactive_losses_mvar"]
            )
            if not math.isclose(reactive_accounted, 0.0, abs_tol=atol, rel_tol=rtol):
                return False
        return True
    except (KeyError, TypeError, ValueError, IndexError, OverflowError):
        return False
