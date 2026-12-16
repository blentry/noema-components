"""Compare local EnergyPlus 8.8 simulation with pinned local-run references."""

import math


def check(outputs, parameters):
    try:
        reference = parameters["reference"]
        inputs = parameters["inputs"]
        if parameters["scope"] != "BESTEST 600 and 910 Tucson annual simulation reproducibility":
            return False
        if inputs["request"].get("case_numbers", ["600", "910"]) != ["600", "910"]:
            return False
        result = outputs["result"]
        if result["energyplus_version"] != reference["energyplus_version"]:
            return False
        if result["weather_sha256"] != reference["weather_sha256"]:
            return False
        if result["upstream_gsr_cases"] != reference["upstream_gsr_cases"]:
            return False
        if result["historical_comparison_tool_versions"] != reference["historical_comparison_tool_versions"]:
            return False
        if result["historical_totals_mwh"] != reference["historical_totals_mwh"]:
            return False
        atol = float(parameters.get("atol", 1e-8))
        rtol = float(parameters.get("rtol", 1e-8))
        for actual, expected in zip(result["scenarios"], reference["scenarios"]):
            if actual["case_number"] != expected["case_number"]:
                return False
            for key in ("annual_heating_mwh", "annual_cooling_mwh"):
                if not math.isclose(actual[key], expected[key], rel_tol=rtol, abs_tol=atol):
                    return False
            for bound in ("minimum", "maximum"):
                if not math.isclose(
                    actual["temperature_range_c"][bound],
                    expected["temperature_range_c"][bound],
                    rel_tol=rtol, abs_tol=atol,
                ):
                    return False
            hourly = {point["hour_index"]: point for point in actual["hourly"]}
            for point in expected["checkpoints"]:
                row = hourly.get(point["hour_index"])
                if row is None:
                    return False
                for key, value in point.items():
                    if key == "hour_index":
                        continue
                    if not math.isclose(row[key], value, rel_tol=rtol, abs_tol=atol):
                        return False
        return True
    except (KeyError, IndexError, TypeError, ValueError, OverflowError):
        return False
