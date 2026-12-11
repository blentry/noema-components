"""Verify exported P2 fields and compare displacements on successively finer meshes."""
from datetime import datetime, timezone
from itertools import pairwise, product
import json
from math import isfinite

import numpy as np

from .series_io import digest, json_bytes, levels, read_field, read_zip, zip_bytes
from .solid_mesh import read_solid

QUANTITIES = ('tip_x', 'tip_y')


def integrate_field(solid, values, recipe):
    """Assemble the weak residual directly from the exported Lagrange nodal values."""
    ids = sorted(solid.coordinates)
    index = {node: i for i, node in enumerate(ids)}
    connectivity = np.array([[index[node] for node in cell] for cell in solid.cells])
    geom = np.array([solid.coordinates[node] for node in ids])[connectivity]
    field = np.array([values[node] for node in ids])[connectivity]
    mu = recipe['shear_Pa']
    nu = recipe['poisson']
    lam = 2 * mu * nu / (1 - 2 * nu)
    body = recipe['density_kg_m3'] * np.asarray(recipe['acceleration_m_s2'])
    local_r = np.zeros_like(field)
    local_b = np.zeros_like(field)
    eye = np.eye(2)
    bary_grad = np.array([[-1, -1], [1, 0], [0, 1]])
    left, right = [0, 1, 2], [1, 2, 0]
    # Map a product Gauss rule from the square to the unit triangle.
    points, weights = np.polynomial.legendre.leggauss(8)
    rule = list(zip((points + 1) / 2, weights / 2, strict=True))
    min_det, orientation = float('inf'), None
    area = 0.0
    for (r, wr), (t, wt) in product(rule, repeat=2):
        s = (1 - r) * t
        bary = np.array([1 - r - s, r, s])
        shape = np.r_[bary * (2 * bary - 1), 4 * bary[left] * bary[right]]
        dshape = np.concatenate([
            (4 * bary - 1)[:, None] * bary_grad,
            4 * (bary[left, None] * bary_grad[right] + bary[right, None] * bary_grad[left]),
        ])
        jac = geom.transpose(0, 2, 1) @ dshape
        det = np.linalg.det(jac)
        if orientation is None:
            orientation = np.sign(det)
        if np.any(det * orientation <= 0):
            raise ValueError('Degenerate or folded reference triangle')
        grad = dshape @ np.linalg.inv(jac)
        F = eye + field.transpose(0, 2, 1) @ grad
        E = (F.transpose(0, 2, 1) @ F - eye) / 2
        S = lam * np.trace(E, axis1=1, axis2=2)[:, None, None] * eye + 2 * mu * E
        P = F @ S
        weight = abs(det) * (wr * wt * (1 - r))
        min_det = min(min_det, float(np.linalg.det(F).min()))
        area += float(weight.sum())
        local_r += weight[:, None, None] * (grad @ P.transpose(0, 2, 1))
        local_b += weight[:, None, None] * (shape[:, None] * body)
    # Convert the test shapes to the Bernstein basis used by the solver. At a
    # vertex a Bernstein shape is its nodal shape plus a quarter of each adjacent
    # midside shape. At a midside node it is half of the nodal shape.
    local = local_r - local_b
    local[:, :3] += 0.25 * (local[:, [3, 4, 5]] + local[:, [5, 3, 4]])
    local[:, 3:] *= 0.5
    residual = np.zeros((len(ids), 2))
    np.add.at(residual, connectivity, local)
    fixed = np.array([node in solid.clamped for node in ids])
    norm = np.linalg.norm(residual[~fixed]) / (mu * recipe['scale_m'])
    return {
        'reconstructed_residual_l2_scaled': float(norm),
        'min_deformation_jacobian_at_quadrature': min_det,
        'gravity_force_N_per_m': (area * body).tolist(),
        'support_reaction_N_per_m': residual[fixed].sum(axis=0).tolist(),
        'max_clamp_displacement_m': max(max(abs(x) for x in values[node]) for node in solid.clamped),
    }


def run(data, parameters):
    recipe = data['recipe']
    original_meshes = read_zip(data['meshes'])
    fields = read_zip(data['fields'])
    records = data['measurements']['levels']
    receipt = data['solver_receipt']
    ordered = levels(recipe)
    if len(ordered) < 2:
        raise ValueError('At least two meshes are needed for a refinement comparison')
    names = {name for name, spec in ordered}
    if (data['measurements']['case'] != recipe['case'] or set(records) != names
            or set(fields) != {f'{name}.csv' for name in names}):
        raise ValueError('Solution levels do not match the recipe')

    evidence = {}
    for name, spec in ordered:
        raw = original_meshes[spec['mesh']]
        solid = read_solid(raw, recipe['solid_group'], recipe['support'])
        if 'solid_cells' in spec and len(solid.cells) != spec['solid_cells']:
            raise ValueError(f'{name}: wrong number of solid triangles')
        record = records[name]
        filename = f'{name}.csv'
        if (record['field'] != filename or record['h_mm'] != spec['h_mm']
                or record['mesh_sha256'] != digest(raw) or digest(raw) != spec['sha256']):
            raise ValueError(f'{name}: wrong field metadata')
        values = read_field(fields[filename])
        if values.keys() != solid.coordinates.keys() or not all(
                isfinite(x) for vector in values.values() for x in vector):
            raise ValueError(f'{name}: expected a finite displacement at every solid P2 node')
        probe = solid.probe_node(recipe['probe_m'])
        expected = {key: {'value': value * 1000, 'unit': 'mm'}
                    for key, value in zip(QUANTITIES, values[probe], strict=True)}
        if record['values'] != expected:
            raise ValueError(f'{name}: measured tip and field disagree')
        evidence[name] = {
            **receipt['levels'][name],
            **integrate_field(solid, values, recipe),
        }
        if evidence[name]['field_sha256'] != digest(fields[filename]):
            raise ValueError(f'{name}: field checksum does not match the solve receipt')

    comparisons = []
    for (coarser, _), (finer, _) in pairwise(ordered):
        quantities = {}
        for q in QUANTITIES:
            previous = records[coarser]['values'][q]['value']
            current = records[finer]['values'][q]['value']
            denomin = max(abs(current), recipe['relative_floor_mm'])
            quantities[q] = {
                'signed_change_mm': current - previous,
                'absolute_change_mm': abs(current - previous),
                'relative_change_pct': 100 * abs(current - previous) / denomin,
            }
        comparisons.append({'from': coarser, 'to': finer, 'quantities': quantities})

    report = {
        'case': recipe['case'],
        'probe_m': recipe['probe_m'],
        'relative_change_formula': '100 * abs(finer - coarser) / max(abs(finer), relative_floor_mm)',
        'relative_floor_mm': recipe['relative_floor_mm'],
        'finest_change_limit_pct': recipe['finest_change_limit_pct'],
        'finest_change_within_limit': all(
            q['relative_change_pct'] <= recipe['finest_change_limit_pct']
            for q in comparisons[-1]['quantities'].values()),
        'comparisons': comparisons,
        'field_checks': evidence,
        'checked_utc': datetime.now(timezone.utc).isoformat(),
    }
    hook = {'schema': recipe['hook_schema'], 'case': recipe['case'], 'levels': records}
    deliverables = {**fields, 'hook.json': json_bytes(hook),
                    'refinement.json': json_bytes(report),
                    'solver.log': data['solver_log'], 'solver-run.json': json_bytes(receipt)}
    return {'delivery': zip_bytes(deliverables), 'verification': report}


def check(data, parameters):
    recipe, report = data['recipe'], data['verification']
    return bool(report['finest_change_within_limit'] and all(
        level['max_clamp_displacement_m'] == 0
        and level['solver_residual_l2_scaled'] <= recipe['solver_tol']
        and level['reconstructed_residual_l2_scaled'] <= recipe['solver_tol']
        and level['min_deformation_jacobian_at_quadrature'] > 0
        for level in report['field_checks'].values()))
