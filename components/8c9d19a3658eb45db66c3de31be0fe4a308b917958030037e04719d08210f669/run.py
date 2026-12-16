"""Run a manufactured-solution P1 finite-element mesh study."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


COMPONENT = Path(__file__).resolve().parent
DEFAULT_REQUEST = {
    "mesh_sizes_m": [0.1, 0.05, 0.025],
    "probes": [{"x": 0.5, "y": 0.5}, {"x": 0.25, "y": 0.5}],
}


def run(inputs: dict, parameters: dict) -> dict:
    request = {**DEFAULT_REQUEST, **inputs["request"]}
    request["mesh_sizes_m"] = [float(size) for size in request["mesh_sizes_m"]]
    mesh_sizes = request["mesh_sizes_m"]
    if len(mesh_sizes) < 2 or any(float(size) <= 0 for size in mesh_sizes):
        raise ValueError("mesh_sizes_m must contain at least two positive sizes")
    if any(mesh_sizes[index] <= mesh_sizes[index + 1] for index in range(len(mesh_sizes) - 1)):
        raise ValueError("mesh_sizes_m must be ordered from coarse to fine")
    gmsh = shutil.which("gmsh")
    if gmsh is None:
        raise RuntimeError("Gmsh executable was not found on PATH")
    version = subprocess.run(
        [gmsh, "-version"], check=True, capture_output=True, text=True
    ).stdout.strip()
    digest_input = hashlib.sha256(json.dumps(request, sort_keys=True).encode())
    digest_input.update(Path(__file__).read_bytes())
    digest_input.update((COMPONENT / "resources/worker.py").read_bytes())
    digest_input.update(version.encode())
    digest = digest_input.hexdigest()

    with tempfile.TemporaryDirectory(prefix=f"noema-poisson-{digest[:16]}-") as workdir:
        request_path = Path(workdir) / "request.json"
        result_path = Path(workdir) / "result.json"
        request_path.write_text(json.dumps(request), encoding="utf-8")
        environment = {**os.environ, "NOEMA_GMSH": gmsh, "PYTHONDONTWRITEBYTECODE": "1"}
        completed = subprocess.run(
            [
                sys.executable,
                str(COMPONENT / "resources" / "worker.py"),
                str(request_path),
                str(result_path),
            ],
            cwd=workdir,
            env=environment,
            capture_output=True,
            text=True,
            timeout=int(parameters.get("timeout_seconds", 3600)),
        )
        if completed.returncode:
            raise RuntimeError(
                f"Poisson mesh study failed with exit code {completed.returncode}: "
                f"{completed.stderr[-4000:]}"
            )
        result = json.loads(result_path.read_text(encoding="utf-8"))

    result["request"] = request
    result["gmsh_version"] = version
    result["material_sha256"] = digest
    return {"result": result}
