"""Validate case limits, AC nodal balances, and branch complex losses."""

from __future__ import annotations

import math
from typing import Any


def check(outputs: dict[str, Any], parameters: dict[str, Any]) -> bool:
    try:
        request = outputs["request"]
        result = outputs["result"]
        if result["case"] != "pglib_opf_case5_pjm" or result["mode"] != request.get(
            "mode", "opf"
        ):
            return False
        if result["success"] is not True:
            return False
        bus_vm = result["bus_vm_pu"]
        if set(bus_vm) != {"1", "2", "3", "4", "5"}:
            return False
        atol = float(parameters.get("atol", 2e-5))
        rtol = float(parameters.get("rtol", 1e-7))
        for bus in bus_vm:
            if not 0.9 - atol <= float(bus_vm[bus]) <= 1.1 + atol:
                return False

        p_net = {bus: 0.0 for bus in bus_vm}
        q_net = {bus: 0.0 for bus in bus_vm}
        p_losses = 0.0
        q_losses = 0.0
        p_incident = {bus: 0.0 for bus in bus_vm}
        for branch in result["branch"]:
            from_bus = str(branch["from_bus"])
            to_bus = str(branch["to_bus"])
            p_from, p_to = float(branch["p_from_mw"]), float(branch["p_to_mw"])
            q_from, q_to = float(branch["q_from_mvar"]), float(branch["q_to_mvar"])
            p_net[from_bus] += p_from
            p_net[to_bus] += p_to
            q_net[from_bus] += q_from
            q_net[to_bus] += q_to
            p_losses += p_from + p_to
            q_losses += q_from + q_to
            p_incident[from_bus] += abs(p_from)
            p_incident[to_bus] += abs(p_to)
            if float(branch["rate_a_mva"]) <= 0:
                return False

        bus_data = {
            "1": (0.0, 0.0),
            "2": (300.0, 98.61),
            "3": (300.0, 98.61),
            "4": (400.0, 131.47),
            "5": (0.0, 0.0),
        }
        generation = result["bus_p_generation_mw"]
        generation_q = result["bus_q_generation_mvar"]
        for bus, (load_p, load_q) in bus_data.items():
            net_injection = float(generation[bus]) - load_p
            if not math.isclose(p_net[bus], net_injection, abs_tol=atol, rel_tol=rtol):
                return False
            if not math.isclose(
                q_net[bus],
                float(generation_q[bus]) - load_q,
                abs_tol=atol,
                rel_tol=rtol,
            ):
                return False
            if abs(net_injection) > atol and p_net[bus] * net_injection <= 0:
                return False
            if (
                abs(net_injection) <= atol
                and p_incident[bus] > atol
                and abs(p_net[bus]) > atol
            ):
                return False

        for generator in result["generator"]:
            slack_dispatch = result["mode"] == "pf" and generator["bus"] == 4
            if (
                not slack_dispatch
                and not generator["p_min_mw"] - atol
                <= generator["p_mw"]
                <= generator["p_max_mw"] + atol
            ):
                return False
            if (
                not generator["q_min_mvar"] - atol
                <= generator["q_mvar"]
                <= generator["q_max_mvar"] + atol
            ):
                return False
        if not math.isclose(
            sum(g["p_mw"] for g in result["generator"]),
            1000.0 + p_losses,
            abs_tol=atol,
            rel_tol=rtol,
        ):
            return False
        if not math.isclose(
            sum(g["q_mvar"] for g in result["generator"]),
            328.69 + q_losses,
            abs_tol=atol,
            rel_tol=rtol,
        ):
            return False
        return math.isfinite(float(result["objective"]))
    except (KeyError, TypeError, ValueError, IndexError, OverflowError):
        return False
