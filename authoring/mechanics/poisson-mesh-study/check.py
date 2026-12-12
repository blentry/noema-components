"""Independently reconstruct and check every P1 mesh level and field."""

import math

import numpy as np
from scipy.sparse import coo_matrix


def _geometry(points: np.ndarray) -> tuple[float, np.ndarray]:
    first, second, third = points
    determinant = (
        (second[0] - first[0]) * (third[1] - first[1])
        - (third[0] - first[0]) * (second[1] - first[1])
    )
    area = abs(determinant) / 2
    gradients = np.array(
        [
            [second[1] - third[1], third[0] - second[0]],
            [third[1] - first[1], first[0] - third[0]],
            [first[1] - second[1], second[0] - first[0]],
        ]
    ) / determinant
    return area, gradients


def _exact(points: np.ndarray) -> np.ndarray:
    return np.sin(np.pi * points[..., 0]) * np.sin(np.pi * points[..., 1])


def _exact_gradient(points: np.ndarray) -> np.ndarray:
    x, y = points[..., 0], points[..., 1]
    return np.stack(
        (
            np.pi * np.cos(np.pi * x) * np.sin(np.pi * y),
            np.pi * np.sin(np.pi * x) * np.cos(np.pi * y),
        ),
        axis=-1,
    )


def _interpolate(point: np.ndarray, nodes: np.ndarray, triangles: np.ndarray, values: np.ndarray):
    for triangle in triangles:
        coordinates = nodes[triangle]
        jacobian = np.column_stack(
            (coordinates[1] - coordinates[0], coordinates[2] - coordinates[0])
        )
        local = np.linalg.solve(jacobian, point - coordinates[0])
        weights = np.array([1.0 - local.sum(), local[0], local[1]])
        if np.min(weights) >= -1e-10:
            return float(weights @ values[triangle])
    return None


def _recomputed_errors(nodes: np.ndarray, triangles: np.ndarray, values: np.ndarray):
    barycentric = np.array(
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
        [
            0.225,
            0.132394152788506,
            0.132394152788506,
            0.132394152788506,
            0.125939180544827,
            0.125939180544827,
            0.125939180544827,
        ]
    )
    l2_error = l2_exact = h1_error = h1_exact = 0.0
    for triangle in triangles:
        coordinates = nodes[triangle]
        area, gradients = _geometry(coordinates)
        points = barycentric @ coordinates
        exact_values = _exact(points)
        approximate_values = barycentric @ values[triangle]
        exact_derivatives = _exact_gradient(points)
        approximate_derivative = values[triangle] @ gradients
        l2_error += area * np.dot(weights, (approximate_values - exact_values) ** 2)
        l2_exact += area * np.dot(weights, exact_values**2)
        h1_error += area * np.dot(
            weights,
            np.sum((approximate_derivative - exact_derivatives) ** 2, axis=1),
        )
        h1_exact += area * np.dot(weights, np.sum(exact_derivatives**2, axis=1))
    return math.sqrt(l2_error / l2_exact), math.sqrt(h1_error / h1_exact)


def _check_level(level: dict, expected_size: float, probes: list[dict]) -> dict | None:
    nodes = np.asarray(level["nodes"], dtype=float)
    triangles = np.asarray(level["triangles"], dtype=int)
    values = np.asarray(level["values"], dtype=float)
    if nodes.ndim != 2 or nodes.shape[1] != 2 or values.shape != (len(nodes),):
        return None
    if triangles.ndim != 2 or triangles.shape[1] != 3:
        return None
    if not np.all(np.isfinite(nodes)) or not np.all(np.isfinite(values)):
        return None
    if np.min(triangles) < 0 or np.max(triangles) >= len(nodes):
        return None
    if not math.isclose(level["requested_h_m"], expected_size, rel_tol=0, abs_tol=1e-15):
        return None
    if len(nodes) != level["node_count"] or len(triangles) != level["triangle_count"]:
        return None

    rows, columns, entries = [], [], []
    load = np.zeros(len(nodes))
    barycentric = np.array(
        [[2 / 3, 1 / 6, 1 / 6], [1 / 6, 2 / 3, 1 / 6], [1 / 6, 1 / 6, 2 / 3]]
    )
    for triangle in triangles:
        coordinates = nodes[triangle]
        area, gradients = _geometry(coordinates)
        if area <= 0:
            return None
        local_stiffness = area * gradients @ gradients.T
        for local_i, global_i in enumerate(triangle):
            for local_j, global_j in enumerate(triangle):
                rows.append(global_i)
                columns.append(global_j)
                entries.append(local_stiffness[local_i, local_j])
        quadrature_points = barycentric @ coordinates
        forcing = 2 * np.pi**2 * _exact(quadrature_points)
        load[triangle] += area / 3 * barycentric.T @ forcing
    stiffness = coo_matrix(
        (entries, (rows, columns)), shape=(len(nodes), len(nodes))
    ).tocsr()
    boundary = np.any(
        (np.abs(nodes) < 1e-10) | (np.abs(nodes - 1) < 1e-10), axis=1
    )
    if not np.any(boundary) or np.max(np.abs(values[boundary])) > 1e-10:
        return None
    residual = stiffness @ values - load
    residual_norm = float(np.max(np.abs(residual[~boundary])))
    if residual_norm > 1e-8 or not math.isclose(
        residual_norm, level["linear_residual_inf"], rel_tol=1e-6, abs_tol=1e-12
    ):
        return None

    for probe in probes:
        point = np.array([probe["x"], probe["y"]], dtype=float)
        interpolated = _interpolate(point, nodes, triangles, values)
        reported = next(
            (
                item
                for item in level["probe_values"]
                if item["x"] == probe["x"] and item["y"] == probe["y"]
            ),
            None,
        )
        if reported is None or interpolated is None:
            return None
        if not math.isclose(interpolated, reported["value"], rel_tol=1e-9, abs_tol=1e-11):
            return None
        if not math.isclose(
            float(_exact(point)), reported["exact_value"], rel_tol=1e-12, abs_tol=1e-12
        ):
            return None

    l2_error, h1_error = _recomputed_errors(nodes, triangles, values)
    max_nodal_error = float(np.max(np.abs(values - _exact(nodes))))
    for key, actual in (
        ("relative_l2_error", l2_error),
        ("relative_h1_seminorm_error", h1_error),
        ("max_nodal_error", max_nodal_error),
    ):
        if not math.isclose(actual, level[key], rel_tol=1e-8, abs_tol=1e-11):
            return None
    return {"l2": l2_error, "h1": h1_error, "nodes": len(nodes), "elements": len(triangles)}


def check(outputs: dict, parameters: dict) -> bool:
    try:
        result = outputs["result"]
        levels = result["levels"]
        submitted = parameters.get("inputs", {}).get("request", outputs["request"])
        if outputs["request"] != submitted:
            return False
        request = {
            "mesh_sizes_m": [0.1, 0.05, 0.025],
            "probes": [{"x": 0.5, "y": 0.5}, {"x": 0.25, "y": 0.5}],
        }
        request.update(outputs["request"])
        if len(levels) != len(request["mesh_sizes_m"]):
            return False
        verified = []
        for level, size in zip(levels, request["mesh_sizes_m"]):
            item = _check_level(level, float(size), request["probes"])
            if item is None:
                return False
            verified.append(item)
        for index, current in enumerate(verified):
            if index + 1 == len(verified):
                continue
            following = verified[index + 1]
            if following["nodes"] <= current["nodes"] or following["elements"] <= current["elements"]:
                return False
            size_ratio = levels[index]["requested_h_m"] / levels[index + 1]["requested_h_m"]
            l2_order = math.log(current["l2"] / following["l2"]) / math.log(size_ratio)
            h1_order = math.log(current["h1"] / following["h1"]) / math.log(size_ratio)
            if following["l2"] >= current["l2"] or following["h1"] >= current["h1"]:
                return False
            if not math.isclose(l2_order, levels[index]["l2_observed_order"], rel_tol=1e-8, abs_tol=1e-10):
                return False
            if not math.isclose(h1_order, levels[index]["h1_observed_order"], rel_tol=1e-8, abs_tol=1e-10):
                return False
        return True
    except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError):
        return False
