"""Input pins and filesystem utilities for the stationary FSI components."""

import hashlib
import json
import math
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

LEVELS = ("coarse", "medium", "fine")
QUANTITIES = {"tip_x": "mm", "tip_y": "mm", "drag": "N/m", "lift": "N/m"}
RESIDUAL_TOL = 1e-9  # Stationary Newton tolerance in the pinned Nutils example.


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path, data):
    path = Path(path)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        try:
            json.dump(data, stream, indent=2, ensure_ascii=False, allow_nan=False)
            stream.write("\n")
            stream.close()
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def pinned_file(path, expected):
    path = Path(path).resolve(strict=True)
    if sha256(path) != expected:
        raise ValueError(f"SHA-256 mismatch: {path}")
    return path


def load_job(job):
    case_file = pinned_file(job["manifest"], job["manifest_sha256"])
    manifest = read_json(case_file)
    if not manifest.get("stationary") or manifest["quantities"] != QUANTITIES:
        raise ValueError("expected a stationary FSI manifest with signed tip displacements and loads")
    if set(manifest["meshes"]) != set(LEVELS):
        raise ValueError(f"expected mesh levels {LEVELS}")
    sizes = [manifest["meshes"][level]["h_mm"] for level in LEVELS]
    if not (all(math.isfinite(h) for h in sizes) and sizes[0] > sizes[1] > sizes[2] > 0):
        raise ValueError("mesh sizes must decrease from coarse through fine")
    meshes = {
        level: pinned_file(case_file.parent / record["path"], record["sha256"])
        for level, record in manifest["meshes"].items()
    }
    return manifest, meshes
