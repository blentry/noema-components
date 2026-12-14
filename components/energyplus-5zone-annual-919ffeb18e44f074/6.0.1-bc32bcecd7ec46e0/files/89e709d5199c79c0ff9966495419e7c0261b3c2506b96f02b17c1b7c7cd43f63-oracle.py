"""Compare an EnergyPlus run with the component's pinned-run reference values."""

import math


def check(outputs, parameters):
    try:
        reference = parameters["reference"]
        inputs = parameters["inputs"]
        scope = parameters["scope"]
        if scope != "EnergyPlus 26.2.0 5ZoneAirCooled with pinned Chicago TMY3 input":
            return False
        if inputs["request"].get("run_period", "annual") != "annual":
            return False
        result = outputs["result"]
        if result["energyplus_version"] != reference["energyplus_version"]:
            return False
        if result["weather"] != reference["weather"]:
            return False
        atol = float(parameters.get("atol", 1e-6))
        rtol = float(parameters.get("rtol", 1e-9))
        for key, expected in reference["annual_energy_kwh"].items():
            if not math.isclose(
                result["annual_energy_kwh"][key], expected,
                rel_tol=rtol, abs_tol=atol,
            ):
                return False
        rows = {row["hour_index"]: row for row in result["series"]}
        for checkpoint in reference["checkpoints"]:
            row = rows.get(checkpoint["hour_index"])
            if row is None:
                return False
            for field, expected in checkpoint.items():
                if field == "hour_index":
                    continue
                if field in ("zone_mean_air_temperature_c",):
                    for zone, value in expected.items():
                        if not math.isclose(
                            row[field][zone], value, rel_tol=rtol, abs_tol=atol
                        ):
                            return False
                elif isinstance(expected, dict):
                    for name, value in expected.items():
                        if not math.isclose(
                            row[field][name], value, rel_tol=rtol, abs_tol=atol
                        ):
                            return False
                elif not math.isclose(row[field], expected, rel_tol=rtol, abs_tol=atol):
                    return False
        for zone, expected in reference["zone_temperature_range_c"].items():
            actual = result["zone_temperature_range_c"][zone]
            for key, value in expected.items():
                if not math.isclose(actual[key], value, rel_tol=rtol, abs_tol=atol):
                    return False
        return True
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
