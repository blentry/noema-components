"""Validate and deliver a coupled P2/P2/P1 series on original Gmsh nodes."""

from collections import Counter
import csv
from math import dist, isclose, isfinite
import os
from pathlib import Path
from shutil import copyfile
from tempfile import NamedTemporaryFile

import jsonschema
import meshio

from .common import LEVELS, QUANTITIES, RESIDUAL_TOL, load_job, pinned_file, read_json, sha256, write_json
from .export_fields import mesh_nodes

HEADER = ["node_id", "dx_m", "dy_m", "vx_m_s", "vy_m_s", "p_Pa"]


def inspect_fields(path, mesh_path, manifest):
    coords, groups = mesh_nodes(mesh_path)
    fields = {}
    with Path(path).open(encoding="utf-8", newline="") as stream:
        rows = csv.reader(stream)
        if next(rows) != HEADER:
            raise ValueError(f"{path}: incorrect FSI columns")
        for row in rows:
            node = int(row[0])
            if len(row) != 6 or node in fields:
                raise ValueError(f"{path}: invalid or duplicate row for node {node}")
            support = (True, True, node in groups["fluid"], node in groups["fluid"], node in groups["pressure"])
            values = tuple(float(token) if token else None for token in row[1:])
            if any((value is not None) != present or (present and not isfinite(value))
                   for value, present in zip(values, support, strict=True)):
                raise ValueError(f"{path}: invalid field support or value at node {node}")
            fields[node] = values
    if fields.keys() != groups["solid"] | groups["fluid"]:
        raise ValueError(f"{path}: field node IDs differ from the union of both domains")

    physical = manifest["physical"]
    mesh = meshio.read(mesh_path)
    lines = mesh.cells_dict["line3"]
    tags = mesh.cell_data_dict["gmsh:physical"]["line3"]
    # Gmsh 2.2 meshio preserves point order in the Nodes section.
    ids = tuple(coords)
    boundaries = {}
    for name in ("inlet", "outlet", "wall", "structure", "cylinder"):
        tag = mesh.field_data[name][0]
        boundaries[name] = {ids[index] for index in lines[tags == tag].flat}
        if not boundaries[name]:
            raise ValueError(f"{mesh_path}: missing {name} boundary nodes")
    tips = [node for node in groups["solid"] if dist(coords[node], physical["tip_A_m"]) <= 1e-10]
    if len(tips) != 1:
        raise ValueError(f"{mesh_path}: expected one solid node at original tip A")
    # An edge used by one P2 triangle is exterior to the union. This also
    # finds the clamped root arc, which need not carry a fluid boundary tag.
    edges = Counter(
        tuple(sorted((a, b, m)))
        for a0, a1, a2, m01, m12, m20 in mesh.cells_dict["triangle6"]
        for a, b, m in ((a0, a1, m01), (a1, a2, m12), (a2, a0, m20))
    )
    fixed = {ids[index] for edge, count in edges.items() if count == 1 for index in edge}
    clamp = fixed & groups["solid"]
    no_slip = (boundaries["wall"] | boundaries["cylinder"] | boundaries["structure"]) & groups["fluid"]
    height = physical["channel_height_m"]
    mean = physical["fluid"]["mean_inlet_m_s"]

    def inlet_error(node):
        y = coords[node][1] / height
        return dist(fields[node][2:4], (6 * mean * y * (1 - y), 0))

    return {
        "rows": len(fields),
        "fluid_velocity_rows": len(groups["fluid"]),
        "fluid_corner_pressure_rows": len(groups["pressure"]),
        "tip_node_id": tips[0],
        "tip_mm": [1000 * value for value in fields[tips[0]][:2]],
        "max_fixed_displacement_m": max(dist(fields[node][:2], (0, 0)) for node in fixed),
        "max_clamp_displacement_m": max(dist(fields[node][:2], (0, 0)) for node in clamp),
        "max_no_slip_speed_m_s": max(dist(fields[node][2:4], (0, 0)) for node in no_slip),
        "max_inlet_profile_error_m_s": max(map(inlet_error, boundaries["inlet"])),
        "max_outlet_transverse_speed_m_s": max(abs(fields[node][3]) for node in boundaries["outlet"]),
    }


def install_file(source, target):
    with NamedTemporaryFile(dir=target.parent, delete=False) as stream:
        tmp = Path(stream.name)
    try:
        copyfile(source, tmp)
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)


def run(inputs, parameters, *, action_key=None):
    job, series = inputs["job"], inputs["series"]
    manifest, meshes = load_job(job)
    schema = read_json(pinned_file(job["hook_schema"], job["hook_schema_sha256"]))
    stage, output = Path(job["stage_dir"]), Path(job["output_dir"])
    data = series["levels"]
    if series["case"] != manifest["case"] or set(data) != set(LEVELS):
        raise ValueError("coupled solution series does not match its manifest")
    hook = {
        "schema": "noema.turek-hook.v1",
        "case": manifest["case"],
        "levels": {level: data[level]["record"] for level in LEVELS},
    }
    jsonschema.Draft202012Validator(schema).validate(hook)
    fields = {}
    for level in LEVELS:
        solved = data[level]
        expected = manifest["meshes"][level]
        record = solved["record"]
        if (record["mesh_sha256"], record["h_mm"], record["field"]) != (
            expected["sha256"], expected["h_mm"], f"{level}.csv"
        ):
            raise ValueError(f"{level}: mesh identity or field name mismatch")
        csv_path = pinned_file(stage / record["field"], solved["csv_sha256"])
        pinned_file(stage / f"{level}.log", solved["log_sha256"])
        values = record["values"]
        if any(not isfinite(values[name]["value"]) or values[name]["unit"] != unit
               for name, unit in QUANTITIES.items()):
            raise ValueError(f"{level}: non-finite measurement or unit mismatch")
        stats = inspect_fields(csv_path, meshes[level], manifest)
        if not all(isclose(stats["tip_mm"][i], values[name]["value"], rel_tol=1e-12, abs_tol=1e-12)
                   for i, name in enumerate(("tip_x", "tip_y"))):
            raise ValueError(f"{level}: hook tip does not agree with the nodal field")
        diagnostics = solved["checks"]
        if not (0 <= diagnostics["newton_scaled_residual_l2_log"] <= RESIDUAL_TOL
                and diagnostics["min_deformation_jacobian_fluid"] > 0
                and diagnostics["min_deformation_jacobian_solid"] > 0):
            raise ValueError(f"{level}: convergence or sampled deformation check failed")
        fields[level] = stats
    deltas = {
        name: data["fine"]["record"]["values"][name]["value"]
        - data["medium"]["record"]["values"][name]["value"]
        for name in QUANTITIES
    }
    output.mkdir(parents=True, exist_ok=True)
    for level in LEVELS:
        for ext in ("csv", "log"):
            name = f"{level}.{ext}"
            install_file(stage / name, output / name)
    write_json(output / "hook.json", hook)
    write_json(output / "run.json", {
        "job": job, "delivery_action": action_key,
        "solves": data, "csv_checks": fields, "fine_minus_medium": deltas,
        "scope": "Field support, mesh pins, tip agreement, solver residual and sampled Jacobians. Benchmark comparison requires reference data.",
    })
    artifacts = [f"{level}.{ext}" for level in LEVELS for ext in ("csv", "log")] + ["hook.json", "run.json"]
    return {"delivery": {"sha256": {name: sha256(output / name) for name in artifacts}}}


def check(inputs, parameters):
    output = Path(inputs["job"]["output_dir"])
    expected = {f"{level}.{ext}" for level in LEVELS for ext in ("csv", "log")} | {"hook.json", "run.json"}
    actual = inputs["delivery"]["sha256"]
    return set(actual) == expected and all(sha256(output / name) == digest for name, digest in actual.items())
