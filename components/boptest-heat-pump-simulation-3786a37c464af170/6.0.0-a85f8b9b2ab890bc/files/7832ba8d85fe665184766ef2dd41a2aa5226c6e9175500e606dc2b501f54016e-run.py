"""Run the pinned BOPTEST BESTEST hydronic heat-pump FMU."""

import ctypes
import hashlib
import math
import tarfile
import tempfile
from pathlib import Path

import numpy as np
from fmpy import simulate_fmu


COMPONENT_DIR = Path(__file__).resolve().parent
RESOURCES = COMPONENT_DIR / "resources"
FMU_PATH = RESOURCES / "bestest_hydronic_heat_pump-v0.8.0.fmu"
FMU_SHA256 = "674b9500c1c89fdbec64f2c053af8ddcd06afebe63bd7c1b7fc708692a11863e"
FORTRAN_ARCHIVE = RESOURCES / "conda-forge-libgfortran-ng-7.5.0-hdf63c60_13.tar.bz2"
FORTRAN_ARCHIVE_SHA256 = "7ba731a80e351a1d24620ab6a28a65ccaa3e70abf900704e2c5008dc44e3a300"

CONTROL_NAMES = (
    "oveFan_activate",
    "oveFan_u",
    "oveHeaPumY_activate",
    "oveHeaPumY_u",
    "ovePum_activate",
    "ovePum_u",
    "oveTSet_activate",
    "oveTSet_u",
)
OUTPUT_NAMES = (
    "reaTZon_y",
    "reaCOP_y",
    "reaPHeaPum_y",
    "reaQHeaPumCon_y",
    "reaQHeaPumEva_y",
    "reaPFan_y",
    "reaPPumEmi_y",
    "oveHeaPumY_y",
    "oveTSet_y",
    "weaSta_reaWeaTDryBul_y",
)


def _sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _load_fortran_runtime():
    try:
        return ctypes.CDLL("libgfortran.so.4", mode=ctypes.RTLD_GLOBAL), None
    except OSError:
        pass

    if _sha256(FORTRAN_ARCHIVE) != FORTRAN_ARCHIVE_SHA256:
        raise RuntimeError("the pinned libgfortran resource failed its SHA-256 check")
    temporary_directory = tempfile.TemporaryDirectory(prefix="boptest-runtime-")
    library_directory = Path(temporary_directory.name)
    with tarfile.open(FORTRAN_ARCHIVE, "r:bz2") as archive:
        member = archive.getmember("lib/libgfortran.so.4.0.0")
        extracted = archive.extractfile(member)
        if extracted is None:
            temporary_directory.cleanup()
            raise RuntimeError("the pinned libgfortran library is missing")
        library_path = library_directory / "libgfortran.so.4.0.0"
        library_path.write_bytes(extracted.read())
    (library_directory / "libgfortran.so.4").symlink_to(library_path.name)
    try:
        library = ctypes.CDLL(str(library_directory / "libgfortran.so.4"), mode=ctypes.RTLD_GLOBAL)
    except OSError:
        temporary_directory.cleanup()
        raise
    return library, temporary_directory


def _finite_number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    return value


def _validated_schedule(request, duration_s):
    strategy = request.get("strategy_result")
    if not isinstance(strategy, dict):
        raise ValueError("request.strategy_result must be the policy result object")
    schedule = strategy.get("schedule")
    if not isinstance(schedule, list) or not schedule:
        raise ValueError("strategy_result.schedule must be a non-empty list")

    validated = []
    previous_time = None
    for item in schedule:
        time_s = _finite_number(item.get("time_s"), "schedule time_s")
        if previous_time is None and time_s != 0.0:
            raise ValueError("the first control time must be 0 seconds")
        if previous_time is not None and time_s <= previous_time:
            raise ValueError("control times must be strictly increasing")
        if not 0.0 <= time_s <= duration_s:
            raise ValueError("control times must fall within the simulation duration")
        supplied_controls = item.get("controls")
        if not isinstance(supplied_controls, dict) or set(supplied_controls) != set(CONTROL_NAMES):
            raise ValueError("each schedule item must define all eight BOPTEST control inputs")
        controls = dict(supplied_controls)
        for key in ("oveFan_activate", "oveHeaPumY_activate", "ovePum_activate", "oveTSet_activate"):
            if not isinstance(controls[key], bool):
                raise ValueError(f"{key} must be a boolean")
        for key in ("oveFan_u", "oveHeaPumY_u", "ovePum_u", "oveTSet_u"):
            controls[key] = _finite_number(controls[key], key)
        for key in ("oveFan_u", "oveHeaPumY_u", "ovePum_u"):
            if not 0.0 <= controls[key] <= 1.0:
                raise ValueError(f"{key} must be between 0 and 1")
        if not 278.15 <= controls["oveTSet_u"] <= 308.15:
            raise ValueError("oveTSet_u must be between 278.15 and 308.15 K")
        validated.append({"time_s": time_s, "controls": dict(controls)})
        previous_time = time_s

    if validated[-1]["time_s"] < duration_s:
        validated.append({"time_s": duration_s, "controls": dict(validated[-1]["controls"])})
    return validated


def _input_array(schedule, start_time_s):
    dtype = [("time", np.float64)]
    dtype.extend((name, np.bool_ if name.endswith("_activate") else np.float64) for name in CONTROL_NAMES)
    rows = []
    for item in schedule:
        row = {"time": start_time_s + item["time_s"]}
        row.update(item["controls"])
        rows.append(tuple(row[name] for name, _ in dtype))
    return np.array(rows, dtype=dtype)


def _integral_kwh(series, power_key):
    energy_ws = 0.0
    for before, after in zip(series, series[1:]):
        duration_s = after["time_s"] - before["time_s"]
        average_power_w = (before[power_key] + after[power_key]) / 2.0
        energy_ws += average_power_w * duration_s
    return energy_ws / 3_600_000.0


def run(inputs, parameters):
    del parameters
    request = inputs["request"]
    start_time_s = _finite_number(request.get("start_time_s", 0.0), "start_time_s")
    duration_s = _finite_number(request.get("duration_s", 1800.0), "duration_s")
    step_s = _finite_number(request.get("step_s", 30.0), "step_s")
    if start_time_s < 0.0 or duration_s <= 0.0 or step_s <= 0.0:
        raise ValueError("start_time_s must be non-negative; duration_s and step_s must be positive")
    stop_time_s = start_time_s + duration_s
    if stop_time_s > 31_536_000.0:
        raise ValueError("the requested interval exceeds the pinned one-year weather data")
    schedule = _validated_schedule(request, duration_s)

    if _sha256(FMU_PATH) != FMU_SHA256:
        raise RuntimeError("the BOPTEST FMU failed its SHA-256 check")
    fmu_inputs = _input_array(schedule, start_time_s)
    runtime_library, temporary_runtime = _load_fortran_runtime()
    try:
        raw = simulate_fmu(
            str(FMU_PATH),
            validate=False,
            start_time=start_time_s,
            stop_time=stop_time_s,
            step_size=step_s,
            output_interval=step_s,
            input=fmu_inputs,
            output=list(OUTPUT_NAMES),
        )
    finally:
        del runtime_library
        if temporary_runtime is not None:
            temporary_runtime.cleanup()

    series = []
    for row in raw:
        series.append(
            {
                "time_s": float(row["time"] - start_time_s),
                "zone_temperature_k": float(row["reaTZon_y"]),
                "cop": float(row["reaCOP_y"]),
                "compressor_power_w": float(row["reaPHeaPum_y"]),
                "condenser_heat_w": float(row["reaQHeaPumCon_y"]),
                "evaporator_heat_w": float(row["reaQHeaPumEva_y"]),
                "fan_power_w": float(row["reaPFan_y"]),
                "emission_pump_power_w": float(row["reaPPumEmi_y"]),
                "compressor_fraction": float(row["oveHeaPumY_y"]),
                "setpoint_k": float(row["oveTSet_y"]),
                "outdoor_temperature_k": float(row["weaSta_reaWeaTDryBul_y"]),
            }
        )
    total_power = [
        {
            **item,
            "total_electric_power_w": item["compressor_power_w"]
            + item["fan_power_w"]
            + item["emission_pump_power_w"],
        }
        for item in series
    ]
    return {
        "result": {
            "model": "BOPTEST bestest_hydronic_heat_pump v0.8.0",
            "start_time_s": start_time_s,
            "duration_s": duration_s,
            "step_s": step_s,
            "control_schedule": schedule,
            "series": total_power,
            "energy_kwh": {
                "compressor": _integral_kwh(total_power, "compressor_power_w"),
                "total_electric": _integral_kwh(total_power, "total_electric_power_w"),
                "condenser_heat": _integral_kwh(total_power, "condenser_heat_w"),
            },
        }
    }
