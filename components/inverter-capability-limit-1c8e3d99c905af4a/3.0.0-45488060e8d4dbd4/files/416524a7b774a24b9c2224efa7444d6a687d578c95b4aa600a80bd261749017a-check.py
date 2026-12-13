"""Check inverter direction limits and its apparent-power capability circle."""

from __future__ import annotations

import math
from typing import Any


def check(outputs: dict[str, Any], parameters: dict[str, Any]) -> bool:
    try:
        request = outputs["request"]
        result = outputs["result"]
        inverter = request["inverter"]
        p_request = request["battery_p_kw"]
        q_request = request.get("q_command_kvar", 0.0)
        if not isinstance(q_request, list):
            q_request = [q_request] * len(p_request)
        p_values = result["battery_p_kw"]
        q_values = result["battery_q_kvar"]
        s_values = result["apparent_power_kva"]
        p_curtailed = result["active_power_curtailed_kw"]
        q_limited = result["reactive_power_limited_kvar"]
        n = len(p_request)
        if not all(
            len(values) == n
            for values in (
                q_request,
                p_values,
                q_values,
                s_values,
                p_curtailed,
                q_limited,
            )
        ):
            return False
        rated = float(inverter["s_rated_kva"])
        charge = float(inverter["charge_limit_kw"])
        discharge = float(inverter["discharge_limit_kw"])
        q_inject = float(inverter.get("q_inject_limit_kvar", rated))
        q_absorb = float(inverter.get("q_absorb_limit_kvar", rated))
        atol = float(parameters.get("atol", 1e-8))
        rtol = float(parameters.get("rtol", 1e-8))
        for i in range(n):
            p, q = float(p_values[i]), float(q_values[i])
            if (
                p < -charge - atol
                or p > discharge + atol
                or q < -q_absorb - atol
                or q > q_inject + atol
            ):
                return False
            if abs(float(p_request[i])) <= atol and abs(p) > atol:
                return False
            if float(p_request[i]) * p < -atol or float(q_request[i]) * q < -atol:
                return False
            if p * p + q * q > rated * rated + atol * rated * 2:
                return False
            if not math.isclose(
                float(s_values[i]), math.hypot(p, q), abs_tol=atol, rel_tol=rtol
            ):
                return False
            expected_p_curtailment = max(0.0, abs(float(p_request[i])) - abs(p))
            if not math.isclose(
                float(p_curtailed[i]),
                expected_p_curtailment,
                abs_tol=atol,
                rel_tol=rtol,
            ):
                return False
            expected_q_curtailment = max(0.0, abs(float(q_request[i])) - abs(q))
            if not math.isclose(
                float(q_limited[i]), expected_q_curtailment, abs_tol=atol, rel_tol=rtol
            ):
                return False
        return True
    except (KeyError, TypeError, ValueError, IndexError, OverflowError):
        return False
