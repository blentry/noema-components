"""Solve static, plane-strain St. Venant–Kirchhoff problems on tagged P2 meshes.

The weak form and displacement scaling follow the supplied Evalf Nutils 9.1
Turek example, under the accompanying MIT license.
"""
from datetime import datetime, timezone
from importlib.metadata import version
from io import StringIO
from math import isfinite
import platform
from time import perf_counter
from tempfile import TemporaryFile

import numpy as np
import treelog
from nutils import function, matrix, mesh, solver
from nutils.expression_v2 import Namespace

from .export_fields import sample_nodal
from .series_io import digest, field_csv, json_bytes, levels, read_zip, zip_bytes
from .solid_mesh import read_solid


class StreamLog(treelog.StdoutLog):
    def __init__(self, stream):
        super().__init__()
        self.stream = stream

    def write(self, message, level):
        print(' > '.join((*self.currentcontext, message)), file=self.stream)


def solve_level(solid, recipe):
    rho = recipe['density_kg_m3']
    nu = recipe['poisson']
    mu = recipe['shear_Pa']
    scale = recipe['scale_m']
    acceleration = np.asarray(recipe['acceleration_m_s2'], dtype=float)
    if (not all(map(isfinite, (rho, nu, mu, scale))) or rho <= 0 or mu <= 0
            or scale <= 0 or not -1 < nu < 0.5 or acceleration.shape != (2,)
            or not np.isfinite(acceleration).all()):
        raise ValueError('Invalid material, scale or acceleration')

    with TemporaryFile() as mesh_file:
        mesh_file.write(solid.nutils_mesh)
        mesh_file.seek(0)
        topo, geom = mesh.gmsh(mesh_file)
    degree = recipe['integration_degree']
    ns = Namespace()
    ns.X = geom
    ns.define_for('X', gradient='∇', jacobians=('dV', 'dS'))
    ns.I = function.eye(2)
    ns.u = topo.field('u', btype='std', degree=2, shape=(2,)) * scale
    ns.F_ij = 'I_ij + ∇_j(u_i)'
    ns.E_ij = '.5 (F_ki F_kj - I_ij)'
    ns.lam = 2 * mu * nu / (1 - 2 * nu)
    ns.mu = mu
    ns.S_ij = 'lam E_kk I_ij + 2 mu E_ij'
    ns.P_ij = 'F_ik S_kj'
    ns.body = rho * acceleration
    ns.v = function.replace_arguments(ns.u, 'u:v') / (mu * scale**2)
    residual = topo.integral('(∇_j(v_i) P_ij - v_i body_i) dV' @ ns, degree=degree)
    clamp_form = topo.boundary['fixed_support'].integral('u_i u_i dS' @ ns, degree=degree) / scale**3
    constraints = solver.System(clamp_form, trial='u').solve_constraints(droptol=1e-9)
    system = solver.System(residual, trial='u', test='v')
    solved = system.solve(constrain=constraints, tol=recipe['solver_tol'], maxiter=50)
    constrained_args, free = system.deconstruct(solved, constraints)
    free_residual = float(np.linalg.norm(system.assemble_residual(constrained_args, free)))
    nodal, = sample_nodal(topo, geom, solved, (ns.u,), solid.coordinates, solid.coordinates)
    probe = solid.probe_node(recipe['probe_m'])
    return nodal, probe, free_residual, int(free.size)


def run(data, parameters):
    recipe = data['recipe']
    meshes = read_zip(data['meshes'])
    files, records, diagnostics = {}, {}, {}
    log = StringIO()
    started = datetime.now(timezone.utc).isoformat()
    with matrix.backend('scipy'), treelog.set(StreamLog(log)):
        for name, level in levels(recipe):
            begin = perf_counter()
            raw = meshes[level['mesh']]
            mesh_sha = digest(raw)
            if mesh_sha != level['sha256']:
                raise ValueError(f'{name}: mesh digest mismatch')
            solid = read_solid(raw, recipe['solid_group'], recipe['support'])
            treelog.info(f'{name}: {len(solid.cells)} P2 triangles, mesh SHA-256 {mesh_sha}')
            field, probe, residual, free_dofs = solve_level(solid, recipe)
            filename = f'{name}.csv'
            files[filename] = field_csv(solid.coordinates, field)
            records[name] = {
                'h_mm': level['h_mm'], 'mesh_sha256': mesh_sha, 'field': filename,
                'values': {key: {'value': float(value * 1000), 'unit': 'mm'}
                           for key, value in zip(('tip_x', 'tip_y'), field[probe], strict=True)},
            }
            diagnostics[name] = {
                'nodes': len(solid.coordinates), 'cells': len(solid.cells),
                'clamp_nodes': len(solid.clamped), 'probe_node': probe, 'free_dofs': free_dofs,
                'solver_residual_l2_scaled': residual, 'solve_seconds': perf_counter() - begin,
                'field_sha256': digest(files[filename]),
            }
            if free_dofs != 2 * (len(solid.coordinates) - len(solid.clamped)):
                raise ValueError(f'{name}: clamp degrees of freedom do not match mesh nodes')
    receipt = {
        'started_utc': started, 'finished_utc': datetime.now(timezone.utc).isoformat(),
        'Python': platform.python_version(),
        'packages': {name: version(name) for name in ('noema', 'nutils', 'numpy', 'scipy', 'meshio', 'treelog')},
        'matrix_backend': 'scipy', 'integration_degree': recipe['integration_degree'],
        'solver_tolerance': recipe['solver_tol'], 'levels': diagnostics,
    }
    return {'fields': zip_bytes(files), 'measurements': {'case': recipe['case'], 'levels': records},
            'solver_receipt': receipt, 'solver_log': log.getvalue().encode()}


def check_solver(data, parameters):
    return bool(data['solver_receipt']['levels'] and all(
        0 <= level['solver_residual_l2_scaled'] <= data['recipe']['solver_tol']
        for level in data['solver_receipt']['levels'].values()))
