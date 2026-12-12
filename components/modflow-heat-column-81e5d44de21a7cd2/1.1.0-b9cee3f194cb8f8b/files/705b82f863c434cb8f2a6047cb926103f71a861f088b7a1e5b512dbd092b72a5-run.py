"""Run the USGS ex-gwt-stallman input and read its double-precision GWT output."""

import hashlib
import math
import os
import struct
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

MF6_SHA256 = "b0e4f30e0bde8ae19f7541e55edeed74bb98f7a6bb5b6ce4c2879a0d2b7c5961"
FIXTURE_SHA256 = "a7a689b1f1daa2b268908bef3fcebc3da7113bfe27401fa8e9006b343cae3a27"
PERIOD_S = 525600
PERIODS = 600
PLOT_TIME_S = 284349600
LAYERS = [0, 1, 2, 10, 20, 40, 80, 119]
# The example plots the top of each layer, starting at the land surface.
DEPTH_M = [0.0, 0.1, *[i * 0.5 for i in range(1, 119)]]
# KSTP, KPER, PERTIM, TOTIM, TEXT, NCOL, NROW, ILAY, one double per 1x1 layer.
RECORD = struct.Struct("<iidd16siiid")


def _verify(path, expected):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"SHA-256 mismatch for {path.name}")


def _read_columns(data):
    if len(data) != PERIODS * len(DEPTH_M) * RECORD.size:
        raise ValueError("Expected 600 complete 120-layer GWT columns")
    records = RECORD.iter_unpack(data)
    for period in range(1, PERIODS + 1):
        time = period * PERIOD_S
        column = []
        for layer in range(1, len(DEPTH_M) + 1):
            step, kper, elapsed, total, label, cols, rows, ilay, temp = next(records)
            if (
                (step, kper, elapsed, total) != (6, period, PERIOD_S, time)
                or label.strip() != b"CONCENTRATION"
                or (cols, rows, ilay) != (1, 1, layer)
                or not math.isfinite(temp)
                or abs(temp) >= 1e30  # MODFLOW inactive/dry cell markers
            ):
                raise ValueError(
                    f"Invalid GWT record at period {period}, layer {layer}"
                )
            column.append(temp)
        yield time, column


def _discrepancy(times, depths, columns):
    """Stallman periodic solution evaluated at the actual period ends."""
    year = 365 * 86400
    heat_capacity = 800 * 2630 * (1 - 0.35) + 4174 * 1000 * 0.35
    conductivity = 1.503
    k = math.pi * heat_capacity / conductivity / year
    v = 5e-7 * 4174 * 1000 / (2 * conductivity)
    root = math.sqrt(k * k + v**4 / 4)
    attenuation = math.sqrt(root + v * v / 2) - v
    phase = math.sqrt(root - v * v / 2)
    errors = []
    for time, column in zip(times, columns, strict=True):
        for depth, temperature in zip(depths, column, strict=True):
            reference = 10 + 5 * math.exp(-attenuation * depth) * math.sin(
                math.tau * time / year - phase * depth
            )
            errors.append(abs(temperature - reference))
    return {
        "max_abs_error_c": max(errors),
        "rmse_c": math.sqrt(math.fsum(e * e for e in errors) / len(errors)),
    }


def run(inputs, parameters):
    if inputs != {"request": {"fixture": "ex-gwt-stallman"}}:
        raise ValueError("Expected the fixed ex-gwt-stallman request")
    executable = os.environ.get("NOEMA_TOOL_MF6_EXE") or os.environ.get("MF6_EXE")
    if not executable:
        raise ValueError("Set MF6_EXE to the pinned MODFLOW 6.6.1 executable")
    solver = Path(executable).resolve()
    fixture = Path(__file__).parent / "resources" / "ex-gwt-stallman.zip"
    _verify(solver, MF6_SHA256)
    _verify(fixture, FIXTURE_SHA256)
    with TemporaryDirectory(prefix="modflow-heat-") as work:
        with ZipFile(fixture) as archive:
            archive.extractall(work)
        completed = subprocess.run(
            [solver],
            cwd=work,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=300,
        )
        if (
            completed.returncode
            or "Normal termination of simulation." not in completed.stdout
        ):
            raise RuntimeError(f"MODFLOW run failed: {completed.stdout[-2000:]}")
        data = (Path(work) / "trans.ucn").read_bytes()

    times, columns = [], []
    for time, column in _read_columns(data):
        times.append(time)
        columns.append(column)
    profile = columns[times.index(PLOT_TIME_S)]
    samples = [[column[i] for i in LAYERS] for column in columns]
    depths = [DEPTH_M[i] for i in LAYERS]
    return {
        "result": {
            "solver": "MODFLOW 6.6.1",
            "normal_termination": True,
            "mf6_sha256": MF6_SHA256,
            "fixture_sha256": FIXTURE_SHA256,
            "trajectory": {
                "layer_indices": LAYERS.copy(),
                "depth_m": depths,
                "time_s": times,
                "temperature_c": samples,
            },
            "profile": {
                "time_s": PLOT_TIME_S,
                "depth_m": DEPTH_M.copy(),
                "temperature_c": profile,
            },
            "analytical_discrepancy": {
                "trajectory": _discrepancy(times, depths, samples),
                "profile": _discrepancy([PLOT_TIME_S], DEPTH_M, [profile]),
                "acceptance_threshold_applied": False,
            },
        }
    }
