"""Noema entry point for the serial stationary FSI mesh series."""

from datetime import datetime, timezone
import fcntl
import os
from pathlib import Path
import subprocess
import sys

from .common import LEVELS, load_job, read_json, sha256, write_json


def run(inputs, parameters, *, action_key=None):
    job = inputs["job"]
    stage = Path(job["stage_dir"]).resolve()
    stage.mkdir(parents=True, exist_ok=True)
    with (stage / "series.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return {"series": run_series(job, stage, action_key)}


def run_series(job, stage, action_key):
    manifest, meshes = load_job(job)
    gate = Path(job["gate"]) if job.get("gate") else None
    identity = stage / "job.json"
    if identity.exists() and read_json(identity) != job:
        raise ValueError("stage directory already belongs to a different job")
    if not identity.exists():
        write_json(identity, job)
    results = {}
    for level in LEVELS:
        record_path = stage / f"{level}.result.json"
        marker = stage / f"{level}.launch.json"
        log_path = stage / f"{level}.log"
        if not record_path.is_file():
            if marker.exists():
                raise RuntimeError(f"{level} was already launched. Inspect {log_path}.")
            if gate and not gate.is_file():
                raise RuntimeError(f"shared workstation is not ready: {gate}")
            solve_level(
                manifest, level, meshes[level], stage, marker, log_path, gate, action_key
            )
        result = read_json(record_path)
        if sha256(stage / f"{level}.csv") != result["csv_sha256"]:
            raise ValueError(f"saved {level} CSV differs from the completed solve")
        result["launch"] = read_json(marker)
        result["log_sha256"] = sha256(log_path)
        results[level] = result
    return {"case": manifest["case"], "levels": results}


def solve_level(manifest, level, mesh, stage, marker, log_path, gate, action_key):
    spec_path = stage / f"{level}.job.json"
    write_json(spec_path, {
        "physical": manifest["physical"],
        "mesh_record": manifest["meshes"][level],
        "mesh": str(mesh),
        "level": level,
        "stage_dir": str(stage),
    })
    worker = Path(__file__).with_name("worker.py")
    command = [
        "/usr/bin/time", "-v", "/usr/bin/timeout", "--signal=KILL", "3600s",
        sys.executable, "-u", str(worker), str(spec_path),
    ]
    env = os.environ.copy()
    env.update({
        "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
        "BLIS_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1", "PYTHONDONTWRITEBYTECODE": "1",
    })
    write_json(marker, {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "gate": str(gate) if gate else None,
        "gate_mtime_ns": gate.stat().st_mtime_ns if gate else None,
        "action_key": action_key,
        "command": command,
    })
    with log_path.open("x") as stream:
        status = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, env=env).returncode
    if status:
        raise RuntimeError(f"{level} solver returned {status}. See {log_path}.")
