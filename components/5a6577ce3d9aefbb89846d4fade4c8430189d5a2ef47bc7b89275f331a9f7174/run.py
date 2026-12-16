"""Run baseline and feedback scenarios against one pinned BOPTEST FMI building."""

import ctypes
import importlib.util
import json
import math
import tempfile
import tarfile
from pathlib import Path

import ifcopenshell
import ifcopenshell.util.unit
from fmpy import extract
from fmpy.model_description import read_model_description
from fmpy.simulation import instantiate_fmu


COMPONENT = Path(__file__).resolve().parent
FMU = COMPONENT.parent / "boptest-heat-pump-simulation" / "resources" / "bestest_hydronic_heat_pump-v0.8.0.fmu"
LIBGFORTRAN = COMPONENT.parent / "boptest-heat-pump-simulation" / "resources" / "conda-forge-libgfortran-ng-7.5.0-hdf63c60_13.tar.bz2"
LIBGFORTRAN_SHA256 = "7ba731a80e351a1d24620ab6a28a65ccaa3e70abf900704e2c5008dc44e3a300"
SOURCES = json.loads((COMPONENT / "resources/SOURCES.json").read_bytes())
STEP_S = 900
DURATION_S = 86400
MAX_SENSOR_AGE_S = 300
OCCUPIED_START_S = 8 * 3600
OCCUPIED_END_S = 18 * 3600
COMFORT_LOW_C = 20.0
COMFORT_HIGH_C = 26.0


def _sha256(path):
    import hashlib
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _runtime(runtime_archive):
    try:
        return ctypes.CDLL("libgfortran.so.4", mode=ctypes.RTLD_GLOBAL), None
    except OSError:
        pass
    if _sha256(runtime_archive) != LIBGFORTRAN_SHA256:
        raise RuntimeError("the pinned Fortran runtime archive failed SHA-256 verification")
    temporary = tempfile.TemporaryDirectory(prefix="boptest-closed-loop-runtime-")
    directory = Path(temporary.name)
    with tarfile.open(runtime_archive, "r:bz2") as archive:
        library = archive.extractfile("lib/libgfortran.so.4.0.0")
        if library is None:
            temporary.cleanup()
            raise RuntimeError("pinned libgfortran.so.4.0.0 was missing")
        (directory / "libgfortran.so.4.0.0").write_bytes(library.read())
    (directory / "libgfortran.so.4").symlink_to("libgfortran.so.4.0.0")
    try:
        handle = ctypes.CDLL(str(directory / "libgfortran.so.4"), mode=ctypes.RTLD_GLOBAL)
    except OSError:
        temporary.cleanup()
        raise
    return handle, temporary


def _policy_function(selection):
    if not isinstance(selection, dict) or set(selection) != {"implementation", "digest"}:
        raise ValueError("An explicit policy implementation and digest are required")
    binding = SOURCES["controllers"].get(selection["implementation"])
    if binding is None or binding["digest"] != selection["digest"]:
        raise ValueError("Policy is outside the pinned feedback interface")
    path = COMPONENT.parent / binding["entry"]
    if "sha256:" + _sha256(path) != selection["digest"]:
        raise ValueError("Policy source digest mismatch")
    spec = importlib.util.spec_from_file_location("building_heat_pump_policy", path)
    if spec is None or spec.loader is None:
        raise ValueError("Missing heat-pump policy entry")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.run, binding["controller"]


def _ifc_floor_area(path):
    model_path = Path(path).expanduser()
    if not model_path.is_absolute():
        model_path = COMPONENT / model_path
    model = ifcopenshell.open(str(model_path.resolve()))
    project = model.by_type("IfcProject")
    spaces = model.by_type("IfcSpace")
    if len(project) != 1 or not spaces:
        raise ValueError("IFC request requires one project with at least one IfcSpace")
    area_scale = ifcopenshell.util.unit.calculate_unit_scale(model, "AREAUNIT")
    areas = []
    for space in spaces:
        for relation in getattr(space, "IsDefinedBy", ()):
            quantity_set = getattr(relation, "RelatingPropertyDefinition", None)
            if not quantity_set or not quantity_set.is_a("IfcElementQuantity"):
                continue
            if quantity_set.Name != "Qto_SpaceBaseQuantities":
                continue
            quantities = {quantity.Name: quantity for quantity in quantity_set.Quantities}
            selected = next(
                (quantities[name] for name in ("NetFloorArea", "GrossFloorArea")
                 if name in quantities and quantities[name].is_a("IfcQuantityArea")),
                None,
            )
            if selected is None:
                continue
            scale = area_scale
            if selected.Unit:
                scale = ifcopenshell.util.unit.calculate_unit_scale(
                    model, "AREAUNIT", unit=selected.Unit
                )
            area = float(selected.AreaValue) * scale
            if not math.isfinite(area) or area <= 0:
                raise ValueError(f"IfcSpace {space.GlobalId} has an invalid floor area")
            areas.append(area)
            break
        else:
            raise ValueError(f"IfcSpace {space.GlobalId} has no explicit floor area")
    return sum(areas), len(areas)


def _instantiate(unzip_directory, model_description, scenario, stop_time_s):
    fmu = instantiate_fmu(
        unzip_directory,
        model_description,
        "CoSimulation",
        False,
        False,
    )
    variables = {item.name: item for item in model_description.modelVariables}
    fmu.setupExperiment(startTime=0.0, stopTime=float(stop_time_s))
    fmu.enterInitializationMode()
    defaults = {
        "oveFan_activate": False, "oveFan_u": 1.0,
        "oveHeaPumY_activate": False, "oveHeaPumY_u": 1.0,
        "ovePum_activate": False, "ovePum_u": 1.0,
        "oveTSet_activate": False, "oveTSet_u": 294.35,
    }
    for name, value in defaults.items():
        variable = variables[name]
        setter = fmu.setBoolean if variable.type == "Boolean" else fmu.setReal
        setter([variable.valueReference], [value])
    fmu.exitInitializationMode()
    return fmu, variables


def _read(fmu, variables, name):
    return float(fmu.getReal([variables[name].valueReference])[0])


def _write_controls(fmu, variables, controls, activate):
    for name in ("oveFan_activate", "oveHeaPumY_activate", "ovePum_activate", "oveTSet_activate"):
        fmu.setBoolean([variables[name].valueReference], [bool(activate)])
    for name in ("oveFan_u", "oveHeaPumY_u", "ovePum_u", "oveTSet_u"):
        fmu.setReal([variables[name].valueReference], [float(controls[name])])


def _occupied(time_s):
    clock = time_s % DURATION_S
    return OCCUPIED_START_S <= clock < OCCUPIED_END_S


def _comfort_deviation(temperature_k, occupied):
    if not occupied:
        return 0.0
    temperature_c = temperature_k - 273.15
    return max(0.0, COMFORT_LOW_C - temperature_c, temperature_c - COMFORT_HIGH_C)


def _run_scenario(unzip_directory, description, scenario, request, policy, selection):
    fmu, variables = _instantiate(unzip_directory, description, scenario, DURATION_S)
    readings = []
    controls_trace = []
    policy_calls = 0
    accepted_measurement = None
    electric_energy_ws = 0.0
    comfort_degree_seconds = 0.0
    try:
        initial_temperature = _read(fmu, variables, "reaTZon_y")
        initial = {
            "time_s": 0,
            "zone_temperature_k": initial_temperature,
            "outdoor_temperature_k": _read(fmu, variables, "weaSta_reaWeaTDryBul_y"),
            "compressor_power_w": _read(fmu, variables, "reaPHeaPum_y"),
            "fan_power_w": _read(fmu, variables, "reaPFan_y"),
            "emission_pump_power_w": _read(fmu, variables, "reaPPumEmi_y"),
            "occupied": _occupied(0),
        }
        readings.append(initial)
        accepted_measurement = initial_temperature - 273.15

        for time_s in range(0, DURATION_S, STEP_S):
            next_time = time_s + STEP_S
            current_temperature_k = _read(fmu, variables, "reaTZon_y")
            current_temperature_c = current_temperature_k - 273.15
            occupied = _occupied(time_s)
            offset = 0
            if scenario == "clock_fault" and time_s >= request["clock_fault_at_s"]:
                offset = request["sensor_clock_error_s"]
            sensor_timestamp = time_s + offset
            sensor_age = time_s - sensor_timestamp
            sensor_accepted = abs(sensor_age) <= MAX_SENSOR_AGE_S
            if sensor_accepted:
                accepted_measurement = current_temperature_c
            elif accepted_measurement is None:
                raise RuntimeError("clock fault occurred before any valid temperature reading")

            if scenario == "baseline":
                controls = {
                    "oveFan_activate": False, "oveFan_u": 1.0,
                    "oveHeaPumY_activate": False, "oveHeaPumY_u": 1.0,
                    "ovePum_activate": False, "ovePum_u": 1.0,
                    "oveTSet_activate": False, "oveTSet_u": 294.35,
                }
            else:
                policy_result = policy(
                    {"request": {"samples": [{
                        "time_s": 0,
                        "predicted_zone_temperature_c": accepted_measurement,
                        "occupied": occupied,
                    }]}},
                    {},
                )["result"]
                if policy_result["policy"] != selection:
                    raise ValueError("Controller returned a different implementation")
                policy_calls += 1
                controls = policy_result["schedule"][0]["controls"]
            _write_controls(fmu, variables, controls, scenario != "baseline")
            controls_trace.append({
                "time_s": time_s,
                "sensor_timestamp_s": sensor_timestamp,
                "occupied": occupied,
                "controller_temperature_c": accepted_measurement,
                "compressor_fraction": controls["oveHeaPumY_u"],
                "operative_setpoint_k": controls["oveTSet_u"],
                "fan_fraction": controls["oveFan_u"],
                "pump_fraction": controls["ovePum_u"],
                "controls": dict(controls),
                "sensor_clock_offset_s": offset,
                "sensor_age_s": sensor_age,
                "sensor_accepted": sensor_accepted,
            })

            fmu.doStep(currentCommunicationPoint=float(time_s), communicationStepSize=float(STEP_S))
            temperature_k = _read(fmu, variables, "reaTZon_y")
            outdoor_temperature_k = _read(fmu, variables, "weaSta_reaWeaTDryBul_y")
            compressor_power = _read(fmu, variables, "reaPHeaPum_y")
            fan_power = _read(fmu, variables, "reaPFan_y")
            pump_power = _read(fmu, variables, "reaPPumEmi_y")
            electric_power = compressor_power + fan_power + pump_power
            occupied_after = _occupied(next_time)
            previous = readings[-1]
            electric_energy_ws += (
                previous["compressor_power_w"] + previous["fan_power_w"] + previous["emission_pump_power_w"]
                + electric_power
            ) * STEP_S / 2.0
            interval_occupied = _occupied(time_s + STEP_S / 2.0)
            comfort_degree_seconds += (
                _comfort_deviation(previous["zone_temperature_k"], interval_occupied)
                + _comfort_deviation(temperature_k, interval_occupied)
            ) * STEP_S / 2.0
            readings.append({
                "time_s": next_time,
                "zone_temperature_k": temperature_k,
                "outdoor_temperature_k": outdoor_temperature_k,
                "compressor_power_w": compressor_power,
                "fan_power_w": fan_power,
                "emission_pump_power_w": pump_power,
                "occupied": occupied_after,
            })

        return {
            "scenario": scenario,
            "policy_calls": policy_calls,
            "series": readings,
            "control_trace": controls_trace,
            "metrics": {
                "electricity_kwh": electric_energy_ws / 3_600_000.0,
                "electricity_kwh_per_m2": electric_energy_ws / 3_600_000.0 / request["floor_area_m2"],
                "occupied_comfort_degree_hours": comfort_degree_seconds / 3600.0,
                "maximum_zone_temperature_c": max(row["zone_temperature_k"] for row in readings) - 273.15,
                "minimum_zone_temperature_c": min(row["zone_temperature_k"] for row in readings) - 273.15,
                "rejected_sensor_samples": sum(
                    not item["sensor_accepted"] for item in controls_trace
                ),
                "floor_area_m2": request["floor_area_m2"],
            },
        }
    finally:
        fmu.terminate()
        fmu.freeInstance()


def run(inputs, parameters):
    request = inputs["request"]
    if parameters:
        raise ValueError("Policy and plant overrides are not part of the qualified protocol")
    selection = inputs.get("policy")
    policy, controller = _policy_function(selection)
    if "inventory" in inputs:
        inventory = inputs["inventory"]
        if inventory["schema"] != "IFC4" or inventory["area_unit"] != "m2":
            raise ValueError("The simulation requires IFC4 areas in square metres")
        floor_area, space_count = inventory["floor_area_m2"], inventory["space_count"]
    else:
        floor_area, space_count = _ifc_floor_area(request["ifc_path"])
    step_s = int(request.get("step_s", STEP_S))
    duration_s = int(request.get("duration_s", DURATION_S))
    fault_at = int(request.get("clock_fault_at_s", 6 * 3600))
    clock_error = int(request.get("sensor_clock_error_s", -900))
    if step_s != STEP_S or duration_s != DURATION_S:
        raise ValueError("the pinned qualification requires a 900 s step and 86400 s duration")
    if fault_at % STEP_S or not 0 < fault_at < duration_s or not clock_error:
        raise ValueError("clock fault must have a non-zero offset at an interior 900 s boundary")
    fmu_digest = _sha256(FMU)
    if fmu_digest != SOURCES["building_simulator"]["model_sha256"]:
        raise ValueError("FMU source digest mismatch")
    runtime_library, temporary_runtime = _runtime(LIBGFORTRAN)
    try:
        with tempfile.TemporaryDirectory(prefix="boptest-joint-fmu-") as directory:
            extracted = extract(str(FMU), unzipdir=directory)
            description = read_model_description(extracted, validate=False)
            if description.fmiVersion != "2.0":
                raise RuntimeError("the pinned BOPTEST FMU must use FMI 2.0")
            full_request = {
                **request,
                "floor_area_m2": floor_area,
                "ifc_space_count": space_count,
                "clock_fault_at_s": fault_at,
                "sensor_clock_error_s": clock_error,
            }
            scenarios = [
                _run_scenario(extracted, description, name, full_request, policy, selection)
                for name in ("baseline", "feedback", "clock_fault")
            ]
    finally:
        del runtime_library
        if temporary_runtime is not None:
            temporary_runtime.cleanup()
    return {
        "result": {
            "model": "BOPTEST bestest_hydronic_heat_pump v0.8.0",
            "weather": "FMU bundled Brussels TMY",
            "duration_s": duration_s,
            "step_s": step_s,
            "used_policy": selection,
            "controller": controller,
            "fmu_digest": "sha256:" + fmu_digest,
            "occupied_hours": "08:00-18:00 relative to FMU simulation day",
            "comfort_band_c": [COMFORT_LOW_C, COMFORT_HIGH_C],
            "maximum_sensor_age_s": MAX_SENSOR_AGE_S,
            "ifc_floor_area_m2": floor_area,
            "ifc_space_count": space_count,
            "scenarios": scenarios,
        }
    }
