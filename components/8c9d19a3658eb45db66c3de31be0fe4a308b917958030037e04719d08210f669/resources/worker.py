"""Gmsh mesh generation and linear triangular finite-element solve."""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve


request_path, result_path = map(Path, sys.argv[1:3])
request = json.loads(request_path.read_text(encoding="utf-8"))
gmsh = os.environ["NOEMA_GMSH"]


def exact_field(points):
    x, y = points[..., 0], points[..., 1]
    return np.sin(np.pi * x) * np.sin(np.pi * y)


def exact_gradient(points):
    x, y = points[..., 0], points[..., 1]
    return np.stack(
        (
            np.pi * np.cos(np.pi * x) * np.sin(np.pi * y),
            np.pi * np.sin(np.pi * x) * np.cos(np.pi * y),
        ),
        axis=-1,
    )


def read_mesh(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    node_start = lines.index("$Nodes") + 2
    node_count = int(lines[node_start - 1])
    node_rows = [
        [float(value) for value in lines[node_start + index].split()[1:4]]
        for index in range(node_count)
    ]
    nodes = np.asarray(node_rows, dtype=float)
    node_tags = [
        int(lines[node_start + index].split()[0]) for index in range(node_count)
    ]
    tag_to_index = {tag: index for index, tag in enumerate(node_tags)}

    element_marker = lines.index("$Elements")
    element_count = int(lines[element_marker + 1])
    triangles = []
    for row in lines[element_marker + 2 : element_marker + 2 + element_count]:
        values = [int(value) for value in row.split()]
        element_type, tag_count = values[1], values[2]
        if element_type == 2:
            triangles.append(
                [tag_to_index[tag] for tag in values[3 + tag_count : 6 + tag_count]]
            )
    return nodes[:, :2], np.asarray(triangles, dtype=int)


def triangle_terms(coordinates):
    first, second, third = coordinates
    first_edge = second - first
    second_edge = third - first
    twice_area = first_edge[0] * second_edge[1] - first_edge[1] * second_edge[0]
    area = abs(float(twice_area)) / 2.0
    gradients = np.array(
        [
            [second[1] - third[1], third[0] - second[0]],
            [third[1] - first[1], first[0] - third[0]],
            [first[1] - second[1], second[0] - first[0]],
        ]
    ) / twice_area
    return area, gradients


def solve_one(mesh_size, index):
    geo_path = Path(f"mesh-{index}.geo")
    mesh_path = Path(f"mesh-{index}.msh")
    geo_path.write_text(
        "\n".join(
            [
                'SetFactory("Built-in");',
                "Point(1) = {0, 0, 0, %r};" % mesh_size,
                "Point(2) = {1, 0, 0, %r};" % mesh_size,
                "Point(3) = {1, 1, 0, %r};" % mesh_size,
                "Point(4) = {0, 1, 0, %r};" % mesh_size,
                "Line(1) = {1, 2}; Line(2) = {2, 3};",
                "Line(3) = {3, 4}; Line(4) = {4, 1};",
                "Curve Loop(1) = {1, 2, 3, 4};",
                "Plane Surface(1) = {1};",
                "Mesh.MshFileVersion = 2.2;",
                "Mesh.CharacteristicLengthMin = %r;" % mesh_size,
                "Mesh.CharacteristicLengthMax = %r;" % mesh_size,
            ]
        ),
        encoding="utf-8",
    )
    subprocess.run(
        [gmsh, str(geo_path), "-2", "-format", "msh2", "-o", str(mesh_path)],
        check=True,
        capture_output=True,
        text=True,
    )
    nodes, triangles = read_mesh(mesh_path)
    row_indices, column_indices, matrix_values = [], [], []
    load = np.zeros(len(nodes))
    quadrature = np.array(
        [[2 / 3, 1 / 6, 1 / 6], [1 / 6, 2 / 3, 1 / 6], [1 / 6, 1 / 6, 2 / 3]]
    )
    for triangle in triangles:
        area, gradients = triangle_terms(nodes[triangle])
        local_matrix = area * gradients @ gradients.T
        for local_row, global_row in enumerate(triangle):
            for local_column, global_column in enumerate(triangle):
                row_indices.append(global_row)
                column_indices.append(global_column)
                matrix_values.append(local_matrix[local_row, local_column])
        quadrature_points = quadrature @ nodes[triangle]
        source = 2.0 * np.pi**2 * exact_field(quadrature_points)
        local_load = area / 3.0 * quadrature.T @ source
        load[triangle] += local_load

    matrix = coo_matrix(
        (matrix_values, (row_indices, column_indices)),
        shape=(len(nodes), len(nodes)),
    ).tocsr()
    on_boundary = np.any(
        (np.abs(nodes) < 1e-11) | (np.abs(nodes - 1.0) < 1e-11), axis=1
    )
    interior = np.flatnonzero(~on_boundary)
    values = np.zeros(len(nodes))
    values[interior] = spsolve(
        matrix[interior][:, interior], load[interior]
    )

    quadrature_points = np.array(
        [
            [1 / 3, 1 / 3, 1 / 3],
            [0.05971587178977, 0.470142064105115, 0.470142064105115],
            [0.470142064105115, 0.05971587178977, 0.470142064105115],
            [0.470142064105115, 0.470142064105115, 0.05971587178977],
            [0.797426985353087, 0.101286507323456, 0.101286507323456],
            [0.101286507323456, 0.797426985353087, 0.101286507323456],
            [0.101286507323456, 0.101286507323456, 0.797426985353087],
        ]
    )
    weights = np.array(
        [0.225, 0.132394152788506, 0.132394152788506, 0.132394152788506,
         0.125939180544827, 0.125939180544827, 0.125939180544827]
    )
    l2_error_squared = 0.0
    l2_exact_squared = 0.0
    h1_error_squared = 0.0
    h1_exact_squared = 0.0
    for triangle in triangles:
        coordinates = nodes[triangle]
        area, gradients = triangle_terms(coordinates)
        field_gradient = values[triangle] @ gradients
        points = quadrature_points @ coordinates
        exact_values = exact_field(points)
        exact_gradients = exact_gradient(points)
        field_values = quadrature_points @ values[triangle]
        l2_error_squared += area * np.dot(weights, (field_values - exact_values) ** 2)
        l2_exact_squared += area * np.dot(weights, exact_values**2)
        h1_error_squared += area * np.dot(
            weights,
            np.sum((field_gradient - exact_gradients) ** 2, axis=1),
        )
        h1_exact_squared += area * np.dot(
            weights, np.sum(exact_gradients**2, axis=1)
        )

    probe_values = []
    for probe in request["probes"]:
        point = np.array([probe["x"], probe["y"]], dtype=float)
        interpolated = None
        for triangle in triangles:
            coordinates = nodes[triangle]
            transform = np.column_stack(
                (coordinates[1] - coordinates[0], coordinates[2] - coordinates[0])
            )
            second_third = np.linalg.solve(transform, point - coordinates[0])
            barycentric = np.array(
                [1.0 - second_third.sum(), second_third[0], second_third[1]]
            )
            if np.min(barycentric) >= -1e-10:
                interpolated = float(barycentric @ values[triangle])
                break
        if interpolated is None:
            raise ValueError(f"probe lies outside the mesh: {probe}")
        probe_values.append(
            {
                "x": float(point[0]),
                "y": float(point[1]),
                "value": interpolated,
                "exact_value": float(exact_field(point)),
            }
        )

    return {
        "requested_h_m": float(mesh_size),
        "node_count": int(len(nodes)),
        "triangle_count": int(len(triangles)),
        "relative_l2_error": math.sqrt(l2_error_squared / l2_exact_squared),
        "relative_h1_seminorm_error": math.sqrt(h1_error_squared / h1_exact_squared),
        "max_nodal_error": float(np.max(np.abs(values - exact_field(nodes)))),
        "linear_residual_inf": float(np.max(np.abs(matrix @ values - load)[interior])),
        "probe_values": probe_values,
        "nodes": nodes.tolist(),
        "triangles": triangles.tolist(),
        "values": values.tolist(),
    }


levels = [
    solve_one(float(size), index)
    for index, size in enumerate(request["mesh_sizes_m"])
]
for index in range(len(levels) - 1):
    ratio = levels[index]["requested_h_m"] / levels[index + 1]["requested_h_m"]
    levels[index]["l2_observed_order"] = math.log(
        levels[index]["relative_l2_error"] / levels[index + 1]["relative_l2_error"]
    ) / math.log(ratio)
    levels[index]["h1_observed_order"] = math.log(
        levels[index]["relative_h1_seminorm_error"]
        / levels[index + 1]["relative_h1_seminorm_error"]
    ) / math.log(ratio)

result = {
    "problem": "manufactured Poisson field on the unit square",
    "pde": "-laplacian(u)=2*pi^2*sin(pi*x)*sin(pi*y)",
    "exact_solution": "sin(pi*x)*sin(pi*y)",
    "boundary_condition": "u=0 on the complete boundary",
    "element_family": "continuous P1 triangles",
    "levels": levels,
}
result_path.write_text(json.dumps(result, sort_keys=True), encoding="utf-8")
