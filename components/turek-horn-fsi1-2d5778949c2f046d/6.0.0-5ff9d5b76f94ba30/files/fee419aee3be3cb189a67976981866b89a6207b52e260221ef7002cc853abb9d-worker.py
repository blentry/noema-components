"""Adapter from the component request to the pinned upstream Nutils example."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys


request_path, result_path = map(Path, sys.argv[1:3])
request = json.loads(request_path.read_text(encoding="utf-8"))
source = Path(__file__).resolve().parent / "turek.py"
module_spec = importlib.util.spec_from_file_location("pinned_turek", source)
turek = importlib.util.module_from_spec(module_spec)
sys.modules[module_spec.name] = turek
module_spec.loader.exec_module(turek)

mesh_counts = {}
generate_mesh = turek.Domain.generate_mesh


def generate_mesh_with_counts(domain):
    topology, geometry = generate_mesh(domain)
    mesh_counts["fluid_elements"] = len(topology["fluid"])
    mesh_counts["solid_elements"] = len(topology["solid"])
    return topology, geometry


turek.Domain.generate_mesh = generate_mesh_with_counts
forces, tip_displacement = turek.main(
    domain=turek.Domain(
        elemsize=turek.Length(f"{request['mesh_size_mm']}mm"),
        coarsening=float(request["coarsening"]),
    ),
    solid=turek.Solid(density=turek.Density("1kg/L")),
    fluid=turek.Fluid(velocity=turek.Velocity("0.2m/s")),
    dynamic=None,
)
result = {
    "drag_N_per_m": float(
        forces[0] / (turek.Pressure("1Pa") * turek.Length("1m"))
    ),
    "lift_N_per_m": float(
        forces[1] / (turek.Pressure("1Pa") * turek.Length("1m"))
    ),
    "tip_x_mm": float(tip_displacement[0] / turek.Length("1mm")),
    "tip_y_mm": float(tip_displacement[1] / turek.Length("1mm")),
    "fluid_elements": mesh_counts["fluid_elements"],
    "solid_elements": mesh_counts["solid_elements"],
    "mesh_size_mm": float(request["mesh_size_mm"]),
    "coarsening": float(request["coarsening"]),
    "benchmark": "Turek-Hron FSI1 steady",
}
result_path.write_text(json.dumps(result, sort_keys=True), encoding="utf-8")
