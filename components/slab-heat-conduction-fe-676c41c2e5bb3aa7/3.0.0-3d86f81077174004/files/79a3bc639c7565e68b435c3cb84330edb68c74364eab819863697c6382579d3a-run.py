"""Execute the NAFEMS T3 transient heat-conduction solver resource."""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import shutil


COMPONENT = Path(__file__).resolve().parent
DEFAULT_REQUEST = {
    "length_m": 0.1,
    "area_m2": 1.0,
    "conductivity_w_per_m_k": 35.0,
    "density_kg_per_m3": 7200.0,
    "specific_heat_j_per_kg_k": 440.5,
    "boundary_amplitude_c": 100.0,
    "boundary_period_s": 40.0,
    "time_step_s": 0.25,
    "stop_time_s": 32.0,
    "elements": 20,
    "theta": 0.5,
    "probe_x_m": 0.08,
    "probe_time_s": 32.0,
}


def run(inputs: dict, parameters: dict) -> dict:
    request = {**DEFAULT_REQUEST, **inputs["request"]}
    resource = COMPONENT / "resources" / "solver.py"
    digest = hashlib.sha256(
        Path(__file__).read_bytes()
        + resource.read_bytes()
        + json.dumps(request, sort_keys=True).encode()
    ).hexdigest()
    with tempfile.TemporaryDirectory(prefix=f"noema-nafems-t3-{digest[:16]}-") as directory:
        material = Path(directory) / digest / "solver.py"
        material.parent.mkdir()
        shutil.copyfile(resource, material)
        module_spec = importlib.util.spec_from_file_location("nafems_t3_pinned_solver", material)
        solver = importlib.util.module_from_spec(module_spec)
        sys.modules[module_spec.name] = solver
        try:
            module_spec.loader.exec_module(solver)
            result = solver.solve(request)
        finally:
            sys.modules.pop(module_spec.name, None)
    result["request"] = request
    result["resource_sha256"] = hashlib.sha256(resource.read_bytes()).hexdigest()
    result["material_sha256"] = digest
    result["benchmark"] = "NAFEMS T3 transient bar heat conduction"
    return {"result": result}
