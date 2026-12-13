"""Independent consistency, comfort, energy, area, and clock-fault checks."""

import json
import math
from pathlib import Path

import ifcopenshell
import ifcopenshell.util.unit


EXPECTED_SCENARIOS = ("baseline", "feedback", "clock_fault")
STEP_S = 900
DURATION_S = 86400
OCCUPIED_START_S = 8 * 3600
OCCUPIED_END_S = 18 * 3600
MAX_SENSOR_AGE_S = 300


def _ifc_area(path):
    model_path = Path(path).expanduser()
    if not model_path.is_absolute():
        model_path = Path(__file__).resolve().parent / model_path
    model = ifcopenshell.open(str(model_path.resolve()))
    if len(model.by_type("IfcProject")) != 1:
        raise ValueError("IFC input must contain exactly one project")
    scale = ifcopenshell.util.unit.calculate_unit_scale(model, "AREAUNIT")
    areas = []
    for space in model.by_type("IfcSpace"):
        selected = None
        for relation in getattr(space, "IsDefinedBy", ()):
            definition = getattr(relation, "RelatingPropertyDefinition", None)
            if not definition or not definition.is_a("IfcElementQuantity"):
                continue
            if definition.Name != "Qto_SpaceBaseQuantities":
                continue
            quantities = {quantity.Name: quantity for quantity in definition.Quantities}
            selected = next(
                (quantities[name] for name in ("NetFloorArea", "GrossFloorArea")
                 if name in quantities and quantities[name].is_a("IfcQuantityArea")),
                None,
            )
            if selected is not None:
                break
        if selected is None:
            raise ValueError("IFC IfcSpace is missing explicit floor area")
        unit_scale = scale
        if selected.Unit:
            unit_scale = ifcopenshell.util.unit.calculate_unit_scale(
                model, "AREAUNIT", unit=selected.Unit
            )
        areas.append(float(selected.AreaValue) * unit_scale)
    if not areas or any(not math.isfinite(area) or area <= 0.0 for area in areas):
        raise ValueError("IFC spatial areas must be finite and positive")
    return sum(areas), len(areas)


def _comfort_deviation(temperature_k, occupied, band):
    if not occupied:
        return 0.0
    temperature_c = temperature_k - 273.15
    return max(0.0, band[0] - temperature_c, temperature_c - band[1])


def check(outputs, parameters):
    del parameters
    try:
        request = outputs["request"]
        result = outputs["result"]
        sources = json.loads((Path(__file__).parent / "resources/SOURCES.json").read_bytes())
        selected = outputs["policy"]
        implementation = sources["controllers"][selected["implementation"]]
        if (result["used_policy"] != selected or selected["digest"] != implementation["digest"]
                or result["controller"] != implementation["controller"]
                or result["fmu_digest"] != "sha256:" + sources["building_simulator"]["model_sha256"]):
            return False
        band = result["comfort_band_c"]
        floor_area, space_count = _ifc_area(request["ifc_path"])
        if result["duration_s"] != DURATION_S or result["step_s"] != STEP_S:
            return False
        if result["model"] != "BOPTEST bestest_hydronic_heat_pump v0.8.0":
            return False
        if result["weather"] != "FMU bundled Brussels TMY":
            return False
        if result["maximum_sensor_age_s"] != MAX_SENSOR_AGE_S:
            return False
        if result["ifc_space_count"] != space_count:
            return False
        if not math.isclose(
            result["ifc_floor_area_m2"], floor_area,
            rel_tol=1e-10, abs_tol=1e-8,
        ):
            return False
        if len(result["scenarios"]) != len(EXPECTED_SCENARIOS):
            return False
        if tuple(item["scenario"] for item in result["scenarios"]) != EXPECTED_SCENARIOS:
            return False

        baseline_axis = None
        baseline_weather = None
        baseline_initial_temperature = None
        metric_names = (
            "electricity_kwh",
            "electricity_kwh_per_m2",
            "occupied_comfort_degree_hours",
        )
        for scenario in result["scenarios"]:
            series = scenario["series"]
            controls = scenario["control_trace"]
            expected_count = DURATION_S // STEP_S + 1
            if len(series) != expected_count or len(controls) != expected_count - 1:
                return False
            if scenario["policy_calls"] != (0 if scenario["scenario"] == "baseline" else len(controls)):
                return False
            times = [row["time_s"] for row in series]
            if times != list(range(0, DURATION_S + STEP_S, STEP_S)):
                return False
            if baseline_axis is None:
                baseline_axis = times
                baseline_weather = [row["outdoor_temperature_k"] for row in series]
                baseline_initial_temperature = series[0]["zone_temperature_k"]
            elif times != baseline_axis:
                return False
            if [row["outdoor_temperature_k"] for row in series] != baseline_weather:
                return False
            if not math.isclose(
                series[0]["zone_temperature_k"], baseline_initial_temperature,
                rel_tol=0.0, abs_tol=1e-10,
            ):
                return False

            electric_energy_ws = 0.0
            comfort_degree_seconds = 0.0
            rejected = 0
            for index, row in enumerate(series):
                if row["occupied"] != (OCCUPIED_START_S <= row["time_s"] < OCCUPIED_END_S):
                    return False
                for key in (
                    "zone_temperature_k", "outdoor_temperature_k",
                    "compressor_power_w", "fan_power_w", "emission_pump_power_w",
                ):
                    if not math.isfinite(float(row[key])):
                        return False
                if row["compressor_power_w"] < 0 or row["fan_power_w"] < 0:
                    return False
                if index:
                    before = series[index - 1]
                    seconds = row["time_s"] - before["time_s"]
                    if seconds != STEP_S:
                        return False
                    before_power = (
                        before["compressor_power_w"] + before["fan_power_w"]
                        + before["emission_pump_power_w"]
                    )
                    current_power = (
                        row["compressor_power_w"] + row["fan_power_w"]
                        + row["emission_pump_power_w"]
                    )
                    electric_energy_ws += (before_power + current_power) * seconds / 2.0
                    interval_occupied = (
                        OCCUPIED_START_S
                        <= (before["time_s"] + row["time_s"]) / 2.0
                        < OCCUPIED_END_S
                    )
                    comfort_degree_seconds += (
                        _comfort_deviation(before["zone_temperature_k"], interval_occupied, band)
                        + _comfort_deviation(row["zone_temperature_k"], interval_occupied, band)
                    ) * seconds / 2.0

            calculated_energy = electric_energy_ws / 3_600_000.0
            calculated_comfort = comfort_degree_seconds / 3600.0
            calculated_per_area = calculated_energy / result["ifc_floor_area_m2"]
            metrics = scenario["metrics"]
            calculated = {
                "electricity_kwh": calculated_energy,
                "electricity_kwh_per_m2": calculated_per_area,
                "occupied_comfort_degree_hours": calculated_comfort,
            }
            for name in metric_names:
                if not math.isclose(metrics[name], calculated[name], rel_tol=1e-9, abs_tol=1e-8):
                    return False
            if metrics["floor_area_m2"] != result["ifc_floor_area_m2"]:
                return False
            if len(controls) != len(series) - 1:
                return False
            last_accepted_temperature = None
            for index, control in enumerate(controls):
                raw = control["controls"]
                if control["time_s"] != series[index]["time_s"]:
                    return False
                if control["occupied"] != series[index]["occupied"]:
                    return False
                if not all(math.isfinite(float(control[key])) for key in (
                    "controller_temperature_c", "sensor_timestamp_s",
                    "sensor_clock_offset_s", "sensor_age_s",
                )):
                    return False
                if type(control["sensor_accepted"]) is not bool:
                    return False
                if scenario["scenario"] == "clock_fault":
                    fault_at = request["clock_fault_at_s"]
                    error_s = request["sensor_clock_error_s"]
                    expected_offset = error_s if control["time_s"] >= fault_at else 0
                else:
                    expected_offset = 0
                if control["sensor_clock_offset_s"] != expected_offset:
                    return False
                if control["sensor_timestamp_s"] != control["time_s"] + expected_offset:
                    return False
                if control["sensor_age_s"] != control["time_s"] - control["sensor_timestamp_s"]:
                    return False
                expected_acceptance = abs(control["sensor_age_s"]) <= MAX_SENSOR_AGE_S
                if control["sensor_accepted"] != expected_acceptance:
                    return False
                if expected_acceptance:
                    last_accepted_temperature = series[index]["zone_temperature_k"] - 273.15
                else:
                    rejected += 1
                if last_accepted_temperature is not None and not math.isclose(
                    control["controller_temperature_c"],
                    last_accepted_temperature,
                    rel_tol=0.0,
                    abs_tol=1e-10,
                ):
                    return False

                if scenario["scenario"] == "baseline":
                    if any(raw[name] is not False for name in (
                        "oveFan_activate", "oveHeaPumY_activate",
                        "ovePum_activate", "oveTSet_activate",
                    )):
                        return False
                    if raw["oveHeaPumY_u"] != 1.0 or raw["oveTSet_u"] != 294.35:
                        return False
            if scenario["scenario"] in ("feedback", "clock_fault"):
                for index, control in enumerate(controls):
                    if set(control["controls"]) != {
                        "oveFan_activate", "oveFan_u", "oveHeaPumY_activate",
                        "oveHeaPumY_u", "ovePum_activate", "ovePum_u",
                        "oveTSet_activate", "oveTSet_u",
                    }:
                        return False
                    occupied = control["occupied"]
                    setpoint_c = 20.0 if occupied else 17.0
                    temperature_c = control["controller_temperature_c"]
                    if result["controller"] == "proportional-zone-temperature":
                        expected_fraction = min(1.0, 0.5 * max(0.0, setpoint_c - temperature_c - 0.3))
                    elif result["controller"] == "threshold-zone-temperature":
                        expected_fraction = float(temperature_c < setpoint_c)
                    else:
                        return False
                    expected_running = expected_fraction > 0.0
                    expected_controls = control["controls"]
                    if any(expected_controls[name] is not True for name in (
                        "oveFan_activate", "oveHeaPumY_activate",
                        "ovePum_activate", "oveTSet_activate",
                    )):
                        return False
                    if not math.isclose(
                        control["compressor_fraction"], expected_fraction,
                        rel_tol=0.0, abs_tol=1e-10,
                    ):
                        return False
                    if not math.isclose(
                        control["operative_setpoint_k"], setpoint_c + 273.15,
                        rel_tol=0.0, abs_tol=1e-10,
                    ):
                        return False
                    if expected_controls["oveFan_u"] != float(expected_running):
                        return False
                    if expected_controls["ovePum_u"] != float(expected_running):
                        return False
                    if expected_controls["oveHeaPumY_u"] != control["compressor_fraction"]:
                        return False
                    if expected_controls["oveTSet_u"] != control["operative_setpoint_k"]:
                        return False
                    if expected_controls["oveFan_u"] != control["fan_fraction"]:
                        return False
                    if expected_controls["ovePum_u"] != control["pump_fraction"]:
                        return False
            if metrics["rejected_sensor_samples"] != rejected:
                return False
            if not math.isclose(
                metrics["maximum_zone_temperature_c"],
                max(row["zone_temperature_k"] for row in series) - 273.15,
                rel_tol=0.0, abs_tol=1e-10,
            ):
                return False
            if not math.isclose(
                metrics["minimum_zone_temperature_c"],
                min(row["zone_temperature_k"] for row in series) - 273.15,
                rel_tol=0.0, abs_tol=1e-10,
            ):
                return False
        return True
    except (KeyError, IndexError, TypeError, ValueError, OverflowError, ZeroDivisionError):
        return False
