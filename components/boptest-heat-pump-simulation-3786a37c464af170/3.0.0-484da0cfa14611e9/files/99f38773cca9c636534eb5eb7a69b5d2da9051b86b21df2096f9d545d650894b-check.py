"""Independent physical and numerical checks for BOPTEST simulation output."""

import math



def _integrate(series, key):
    energy_ws = 0.0
    for before, after in zip(series, series[1:]):
        interval_s = after["time_s"] - before["time_s"]
        energy_ws += interval_s * (before[key] + after[key]) / 2.0
    return energy_ws / 3_600_000.0


def check(outputs, parameters):
    del parameters
    try:
        request = outputs["request"]
        result = outputs["result"]
        series = result["series"]
        supplied_schedule = request["strategy_result"]["schedule"]
        reported_schedule = result["control_schedule"]
        duration_s = float(request.get("duration_s", 1800.0))
        step_s = float(request.get("step_s", 30.0))
        if result["model"] != "BOPTEST bestest_hydronic_heat_pump v0.8.0":
            return False
        if result["duration_s"] != duration_s or result["step_s"] != step_s:
            return False
        if len(series) < 2 or series[0]["time_s"] != 0.0:
            return False
        if not supplied_schedule:
            return False
        expected_schedule = [
            {"time_s": item["time_s"], "controls": item["controls"]}
            for item in supplied_schedule
        ]
        if expected_schedule[0]["time_s"] != 0.0:
            return False
        previous_command_time = -math.inf
        for item in expected_schedule:
            command_time = item["time_s"]
            controls = item["controls"]
            if (
                isinstance(command_time, bool)
                or not isinstance(command_time, (int, float))
                or not math.isfinite(command_time)
            ):
                return False
            if command_time < 0.0 or command_time > duration_s or command_time <= previous_command_time:
                return False
            previous_command_time = command_time
            if set(controls) != {
                "oveFan_activate", "oveFan_u", "oveHeaPumY_activate",
                "oveHeaPumY_u", "ovePum_activate", "ovePum_u",
                "oveTSet_activate", "oveTSet_u",
            }:
                return False
            for key in (
                "oveFan_activate", "oveHeaPumY_activate",
                "ovePum_activate", "oveTSet_activate",
            ):
                if not isinstance(controls[key], bool):
                    return False
            for key in ("oveFan_u", "oveHeaPumY_u", "ovePum_u", "oveTSet_u"):
                value = controls[key]
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    return False
                if not math.isfinite(value):
                    return False
            if any(not 0.0 <= controls[key] <= 1.0 for key in (
                "oveFan_u", "oveHeaPumY_u", "ovePum_u",
            )):
                return False
            if not 278.15 <= controls["oveTSet_u"] <= 308.15:
                return False
        if expected_schedule[-1]["time_s"] < duration_s:
            expected_schedule.append({
                "time_s": duration_s,
                "controls": expected_schedule[-1]["controls"],
            })
        if reported_schedule != expected_schedule:
            return False
        if not math.isclose(series[-1]["time_s"], duration_s, abs_tol=1e-8):
            return False

        previous_time = -math.inf
        numeric_keys = (
            "time_s", "zone_temperature_k", "cop", "compressor_power_w",
            "condenser_heat_w", "evaporator_heat_w", "fan_power_w",
            "emission_pump_power_w", "compressor_fraction", "setpoint_k",
            "outdoor_temperature_k", "total_electric_power_w",
        )
        for row in series:
            values = [row[key] for key in numeric_keys]
            if not all(math.isfinite(value) for value in values):
                return False
            if row["time_s"] <= previous_time:
                return False
            sample_index = row["time_s"] / step_s
            if not math.isclose(sample_index, round(sample_index), abs_tol=1e-8):
                return False
            previous_time = row["time_s"]
            if not 0.0 <= row["compressor_fraction"] <= 1.0:
                return False
            if row["compressor_power_w"] < 0.0 or row["fan_power_w"] < 0.0:
                return False
            if not 278.15 <= row["setpoint_k"] <= 308.15:
                return False
            heat_balance_residual = (
                row["condenser_heat_w"]
                - row["compressor_power_w"]
                + row["evaporator_heat_w"]
            )
            heat_tolerance = max(0.05, 1e-6 * abs(row["condenser_heat_w"]))
            if abs(heat_balance_residual) > heat_tolerance:
                return False
            if row["compressor_power_w"] > 10.0:
                expected_cop = row["condenser_heat_w"] / row["compressor_power_w"]
                if not math.isclose(row["cop"], expected_cop, rel_tol=1e-6, abs_tol=1e-6):
                    return False
            expected_total_power = (
                row["compressor_power_w"]
                + row["fan_power_w"]
                + row["emission_pump_power_w"]
            )
            if not math.isclose(
                row["total_electric_power_w"], expected_total_power,
                rel_tol=1e-10, abs_tol=1e-8,
            ):
                return False

        expected_energy = {
            "compressor": _integrate(series, "compressor_power_w"),
            "total_electric": _integrate(series, "total_electric_power_w"),
            "condenser_heat": _integrate(series, "condenser_heat_w"),
        }
        for key, value in expected_energy.items():
            if not math.isclose(result["energy_kwh"][key], value, rel_tol=1e-10, abs_tol=1e-12):
                return False
        return True
    except (KeyError, IndexError, TypeError, ValueError, OverflowError):
        return False
