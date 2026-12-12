"""Run the pinned Nutils FSI1 implementation in an isolated temporary folder."""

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
DEFAULT_REQUEST = {"mesh_size_mm": 4.0, "coarsening": 10.0}


def _material_digest(request: dict) -> str:
    digest = hashlib.sha256(json.dumps(request, sort_keys=True).encode())
    for path in sorted((COMPONENT / "resources").rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        digest.update(path.relative_to(COMPONENT).as_posix().encode())
        digest.update(path.read_bytes())
    digest.update(Path(__file__).read_bytes())
    return digest.hexdigest()


def run(inputs: dict, parameters: dict) -> dict:
    request = {**DEFAULT_REQUEST, **inputs["request"]}
    if request["mesh_size_mm"] <= 0 or request["coarsening"] < 1:
        raise ValueError("mesh_size_mm must be positive and coarsening must be at least 1")
    gmsh = shutil.which("gmsh")
    if gmsh is None:
        raise RuntimeError("Gmsh executable was not found on PATH")
    gmsh_version = subprocess.run(
        [gmsh, "-version"], check=True, capture_output=True, text=True
    ).stdout.strip()
    digest = _material_digest(request)
    digest = hashlib.sha256((digest + gmsh_version).encode()).hexdigest()

    with tempfile.TemporaryDirectory(prefix=f"noema-fsi1-{digest[:16]}-") as workdir:
        request_file = Path(workdir) / "request.json"
        result_file = Path(workdir) / "result.json"
        request_file.write_text(json.dumps(request), encoding="utf-8")
        environment = {
            **os.environ,
            "MPLBACKEND": "Agg",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        environment["PATH"] = f"{Path(gmsh).parent}{os.pathsep}{environment['PATH']}"
        completed = subprocess.run(
            [
                sys.executable,
                str(COMPONENT / "resources" / "worker.py"),
                str(request_file),
                str(result_file),
            ],
            cwd=workdir,
            env=environment,
            capture_output=True,
            text=True,
            timeout=int(parameters.get("timeout_seconds", 3600)),
        )
        if completed.returncode:
            raise RuntimeError(
                f"Nutils FSI1 failed with exit code {completed.returncode}: "
                f"{completed.stderr[-4000:]}"
            )
        result = json.loads(result_file.read_text(encoding="utf-8"))

    result["request"] = request
    result["material_sha256"] = digest
    result["gmsh_version"] = gmsh_version
    result["solver"] = "Nutils 9.1 Turek–Hron example"
    return {"result": result}
