"""Compare a full fixed-case result with the independently derived reference."""

import math


def _matches(actual, expected, atol, rtol):
    if isinstance(expected, dict):
        return (
            isinstance(actual, dict)
            and actual.keys() == expected.keys()
            and all(
                _matches(actual[key], value, atol, rtol)
                for key, value in expected.items()
            )
        )
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(_matches(a, e, atol, rtol) for a, e in zip(actual, expected))
        )
    if type(expected) in (int, float):
        return (
            type(actual) in (int, float)
            and math.isfinite(actual)
            and math.isfinite(expected)
            and math.isclose(actual, expected, abs_tol=atol, rel_tol=rtol)
        )
    return type(actual) is type(expected) and actual == expected


def check(outputs, parameters):
    try:
        request = parameters["inputs"]["request"]
        reference = parameters["reference"]
        schedule = request["battery_request"]
        reference = dict(
            reference,
            exchange={
                "mode": "controlled",
                "status": reference["status"],
                "storage_bus": request["storage_bus"],
                "network": request["network"],
                "clock_s": reference["clock_s"],
                "grid_p_mw": [row["grid_p_mw"] for row in reference["network"]["snapshots"]],
            },
            tariff={
                "clock_s": reference["clock_s"],
                "buy_price_per_kwh": schedule["buy_price_per_kwh"],
                "sell_price_per_kwh": schedule["sell_price_per_kwh"],
            },
        )
        atol = parameters.get("atol", 1e-8)
        rtol = parameters.get("rtol", 5e-6)
        return (
            parameters["scope"] == "storage-inverter-grid"
            and isinstance(request, dict)
            and "battery_request" in request
            and _matches(outputs["request"], request, 0, 0)
            and isinstance(reference, dict)
            and reference.get("status") in ("pass", "rejected")
            and {
                "dispatch",
                "inverter",
                "network",
                "clock_s",
                "controller",
                "soc_kwh",
                "temperature_c",
                "loss_kw",
                "limits",
                "operating_window",
            }
            <= reference.keys()
            and all(
                type(v) in (int, float) and math.isfinite(v) and v >= 0
                for v in (atol, rtol)
            )
            and _matches(outputs["result"], reference, atol, rtol)
        )
    except (ArithmeticError, KeyError, TypeError, ValueError):
        return False
