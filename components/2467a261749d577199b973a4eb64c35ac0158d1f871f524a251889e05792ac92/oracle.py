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
        feeder = parameters["inputs"]["feeder"]
        prices = parameters["inputs"]["dispatch_prices"]
        reference = dict(
            reference,
            exchange={
                "mode": "controlled",
                "status": reference["status"],
                "storage_bus": feeder["storage_bus"],
                "network": feeder["network"],
                "clock_s": reference["clock_s"],
                "grid_p_mw": [row["grid_p_mw"] for row in reference["network"]["snapshots"]],
            },
            tariff=prices,
        )
        atol = parameters.get("atol", 1e-8)
        rtol = parameters.get("rtol", 5e-6)
        return (
            parameters["scope"] == "storage-inverter-grid"
            and isinstance(request, dict)
            and "battery" in request
            and feeder["clock_s"] == prices["clock_s"] == reference["clock_s"]
            and all(_matches(outputs[k], v, 0, 0) for k, v in parameters["inputs"].items())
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
