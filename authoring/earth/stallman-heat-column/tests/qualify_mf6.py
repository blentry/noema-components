"""Run the official MF6 Stallman fixture and compare its full depth column."""

from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

import flopy

ROOT = Path(__file__).resolve().parents[1]
TIME_S = 284349600.0
DEPTHS_M = [0.0, 0.1, *[float((i - 1) * 0.5) for i in range(2, 120)]]
SAMPLED_LAYERS = [0, 1, 2, 10, 20, 40, 80, 119]


def analytical_profile(depths: list[float]) -> list[float]:
    mean, amplitude, period = 10.0, 5.0, 365 * 86400.0
    heat_capacity = 800 * 2630 * (1 - 0.35) + 4174 * 1000 * 0.35
    conductivity, flux = 1.503, 5e-7
    k = math.pi * heat_capacity / conductivity / period
    v = flux * 4174 * 1000 / (2 * conductivity)
    root = math.sqrt(k * k + v**4 / 4)
    attenuation = math.sqrt(root + v * v / 2) - v
    phase = math.sqrt(root - v * v / 2)
    return [
        mean
        + amplitude
        * math.exp(-attenuation * depth)
        * math.sin(2 * math.pi * TIME_S / period - phase * depth)
        for depth in depths
    ]


def main() -> None:
    executable = os.environ.get("MF6_EXE")
    if not executable or not Path(executable).is_file():
        raise SystemExit("Set MF6_EXE to a locally installed MF6 6.6.1 executable")
    executable_digest = (
        __import__("hashlib").sha256(Path(executable).read_bytes()).hexdigest()
    )
    if (
        executable_digest
        != "b0e4f30e0bde8ae19f7541e55edeed74bb98f7a6bb5b6ce4c2879a0d2b7c5961"
    ):
        raise RuntimeError(
            f"MF6 executable SHA-256 is not the pinned 6.6.1 binary: {executable_digest}"
        )
    run_dir = Path(
        os.environ.get("EARTH_RUN_DIR", tempfile.mkdtemp(prefix="noema-stallman-"))
    ).resolve()
    run_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ROOT / "resources/ex-gwt-stallman.zip") as archive:
        archive.extractall(run_dir)
    shutil.copy2(executable, run_dir / "mf6")
    log_path = run_dir / "mf6-stallman.log"
    with log_path.open("w", encoding="utf-8") as log:
        completed = subprocess.run(
            [str(run_dir / "mf6")],
            cwd=run_dir,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=False,
        )
    if completed.returncode != 0:
        raise RuntimeError(f"MF6 returned {completed.returncode}. See {log_path}")
    text = log_path.read_text(encoding="utf-8", errors="replace")
    if "Normal termination of simulation" not in text:
        raise RuntimeError(f"MF6 did not report normal termination. See {log_path}")
    output = flopy.utils.HeadFile(str(run_dir / "trans.ucn"), text="CONCENTRATION")
    times = output.get_times()
    actual_time = min(times, key=lambda value: abs(float(value) - TIME_S))
    if not math.isclose(float(actual_time), TIME_S, abs_tol=1e-6):
        raise AssertionError(f"expected MF6 output at {TIME_S}, received {actual_time}")
    actual = output.get_data(totim=actual_time)[:, 0, 0]
    expected = analytical_profile(DEPTHS_M)
    absolute_errors = [
        abs(float(value) - reference) for value, reference in zip(actual, expected)
    ]
    max_error = max(absolute_errors)
    if not all(math.isfinite(float(value)) for value in actual):
        raise AssertionError(
            "MF6 emitted a non-finite temperature in the comparison column"
        )
    report = {
        "solver": "MODFLOW 6.6.1 ex-gwt-stallman",
        "normal_termination": True,
        "mf6_executable_sha256": executable_digest,
        "time_s": TIME_S,
        "layers_compared": len(actual),
        "max_abs_error_c": max_error,
        "acceptance_threshold_applied": False,
        "rmse_c": math.sqrt(
            sum(error * error for error in absolute_errors) / len(absolute_errors)
        ),
        "sampled_layers": [
            {
                "layer": index,
                "depth_m": DEPTHS_M[index],
                "mf6_c": float(actual[index]),
                "stallman_c": expected[index],
                "abs_error_c": absolute_errors[index],
            }
            for index in SAMPLED_LAYERS
        ],
        "run_directory": str(run_dir),
        "log_path": str(log_path),
    }
    report_path = ROOT / "../evidence/stallman-mf6-qualification.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
