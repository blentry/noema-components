"""Validate and deliver steady flow and signed loads to a local output directory."""

import csv
import fcntl
import io
import os
import stat
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from jsonschema import Draft202012Validator
from referencing import Registry

from . import flow_contract as contract


HEADER = ('node_id', *contract.FIELD_UNITS)


def hook_validator(raw):
    schema = contract.read_json(raw)
    if not isinstance(schema, dict):
        raise ValueError('Expected a local Draft 2020-12 hook schema object')
    draft = Draft202012Validator.META_SCHEMA['$id']
    declared = schema.get('$schema', draft)
    if not isinstance(declared, str) or declared.removesuffix('#') != draft:
        raise ValueError('Expected a Draft 2020-12 hook schema')
    Draft202012Validator.check_schema(schema)
    # Registry has no retrieval callback. Internal references can still resolve.
    return Draft202012Validator(schema, registry=Registry())


def axial_flux(edges, points, velocity):
    # Gmsh quadratic line ordering is endpoint, endpoint, midpoint.
    t, weights = np.polynomial.legendre.leggauss(3)
    shape = np.stack((t*(t-1)/2, t*(t+1)/2, 1-t*t), axis=1)
    gradient = np.stack((t-0.5, t+0.5, -2*t), axis=1)
    coords = np.asarray([[points[n] for n in edge] for edge in edges])
    axial = np.asarray([[velocity[n][0] for n in edge] for edge in edges])
    return float(np.sum((axial @ shape.T) * np.linalg.norm(gradient @ coords, axis=-1) * weights))


def boundary_observations(mesh, points, velocity, physical):
    edges = mesh.edges
    inlet, outlet = edges['inlet'], edges['outlet']
    inlet_nodes = {n for edge in inlet for n in edge}
    outlet_nodes = {n for edge in outlet for n in edge}
    fixed_nodes = {n for name in ('wall', 'cylinder', 'structure') for edge in edges[name] for n in edge}
    mean = physical['fluid']['mean_inlet_m_s']
    height = physical['channel_height_m']
    inlet_errors = []
    for n in inlet_nodes:
        y = points[n][1] / height
        vx, vy = velocity[n]
        inlet_errors.append(np.hypot(vx - 6*mean*y*(1-y), vy))
    flux_in = axial_flux(inlet, points, velocity)
    flux_out = axial_flux(outlet, points, velocity)
    return {
        'max_inlet_velocity_error_m_s': float(max(inlet_errors)),
        'max_wall_and_obstacle_speed_m_s': float(max(np.linalg.norm(velocity[n]) for n in fixed_nodes)),
        'max_outlet_transverse_speed_m_s': float(max(abs(velocity[n][1]) for n in outlet_nodes)),
        'inlet_flow_m2_s': flux_in,
        'outlet_flow_m2_s': flux_out,
        'outlet_minus_inlet_m2_s': flux_out - flux_in,
    }



def stage_level(staging, name, details, arrays, mesh, physical):
    contract.verify_arrays(arrays, mesh)
    velocity = dict(zip(mesh.velocity_ids, arrays['velocity'], strict=True))
    pressure = dict(zip(mesh.pressure_ids, arrays['pressure'], strict=True))
    basename = f'{name}.csv'
    with (staging / basename).open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(HEADER)
        for node, (vx, vy) in velocity.items():
            p = format(pressure[node], '.17g') if node in pressure else ''
            writer.writerow((node, format(vx, '.17g'), format(vy, '.17g'), p))
    record = {
        'mesh_sha256': details['sha256'], 'h_mm': details['h_mm'], 'field': basename,
        'values': {key: {'value': float(value), 'unit': unit} for (key, unit), value in
                   zip(contract.FORCE_UNITS.items(), arrays['force'], strict=True)},
    }
    observations = boundary_observations(mesh, mesh.coords, velocity, physical)
    observations.update(velocity_nodes=len(velocity), pressure_nodes=len(pressure))
    return record, observations


def level_arrays(archive, level):
    return {key: archive[f'{level}_{key}'] for key in contract.ARRAY_KEYS}


def validated_flow(inputs, case, meshes):
    expected = contract.flow_metadata(inputs['case_manifest'], case)
    archive = contract.unpack(inputs['flow'])
    expected_keys = {'metadata', 'run_log'}
    for name in meshes:
        expected_keys.update(f'{name}_{key}' for key in contract.ARRAY_KEYS)
    if set(archive) != expected_keys:
        raise ValueError('Unexpected levels or fields in flow data')
    if contract.read_json(contract.array_bytes(archive['metadata'])) != expected:
        raise ValueError('Flow metadata must match the case, meshes and output units')
    for level, mesh in meshes.items():
        contract.verify_arrays(level_arrays(archive, level), mesh)
    log = contract.array_bytes(archive['run_log'])
    log.decode('utf-8')
    return archive, log


def ensure_targets(directory_fd, basenames):
    for name in basenames:
        try:
            mode = os.stat(name, dir_fd=directory_fd, follow_symlinks=False).st_mode
        except FileNotFoundError:
            continue
        if not stat.S_ISREG(mode):
            raise ValueError(f'Delivery target must be a regular file: {name}')


def commit(staging, output, basenames):
    output.mkdir(parents=True, exist_ok=True)
    fd = os.open(output, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        ensure_targets(fd, basenames)
        with TemporaryDirectory(prefix='.flow-', dir=output) as directory:
            pending = Path(directory)
            for name in basenames:
                with (pending / name).open('wb') as stream:
                    stream.write((staging / name).read_bytes())
                    stream.flush()
                    os.fsync(stream.fileno())
            # Publish the hook last so a retry can restore an interrupted delivery.
            for name in basenames:
                os.replace(pending / name, name, dst_dir_fd=fd)
            os.fsync(fd)
    finally:
        os.close(fd)


def run(inputs, parameters, *, action_key):
    job = inputs['job']
    output = contract.absolute_dir(job['output_dir'], exists=False)
    case, meshes = contract.load_case(inputs['case_manifest'], job)
    validator = hook_validator(inputs['hook_schema'])
    archive, log = validated_flow(inputs, case, meshes)
    hook = {'schema': 'noema.turek-hook.v1', 'case': case['case'], 'levels': {}}
    checks = {'delivery_action': action_key, 'levels': {}}
    with TemporaryDirectory(prefix='noema-flow-validation-') as directory:
        staging = Path(directory)
        for name, details in case['meshes'].items():
            record, observations = stage_level(staging, name, details, level_arrays(archive, name),
                                               meshes[name], case['physical'])
            hook['levels'][name] = record
            checks['levels'][name] = observations
        validator.validate(hook)
        (staging / 'solver.log').write_bytes(log)
        (staging / 'checks.json').write_bytes(contract.json_bytes(checks))
        (staging / 'hook.json').write_bytes(contract.json_bytes(hook))
        basenames = [level['field'] for level in hook['levels'].values()]
        basenames += ['checks.json', 'solver.log', 'hook.json']
        files = {name: contract.sha((staging / name).read_bytes()) for name in basenames}
        commit(staging, output, basenames)
    return {'delivery': {'sha256': files, 'levels': checks['levels'], 'forces': hook['levels']}}


def check_csv(raw, mesh):
    velocity_ids, pressure_ids = set(), set()
    reader = csv.reader(io.StringIO(raw.decode('utf-8'), newline=''))
    if tuple(next(reader, ())) != HEADER:
        return False
    for node, vx, vy, pressure in reader:
        node = int(node)
        if node in velocity_ids or not np.isfinite([float(vx), float(vy)]).all():
            return False
        velocity_ids.add(node)
        if pressure:
            if not np.isfinite(float(pressure)):
                return False
            pressure_ids.add(node)
    return velocity_ids == set(mesh.velocity_ids) and pressure_ids == set(mesh.pressure_ids)


def check(inputs, parameters):
    case, meshes = contract.load_case(inputs['case_manifest'], inputs['job'])
    validator = hook_validator(inputs['hook_schema'])
    output = contract.absolute_dir(inputs['job']['output_dir'])
    delivery = inputs['delivery']
    names = {f'{level}.csv' for level in meshes} | {'checks.json', 'solver.log', 'hook.json'}
    if set(delivery['sha256']) != names:
        return False
    fd = os.open(output, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_SH)
        files = {name: contract.read_regular_at(fd, name) for name in names}
    finally:
        os.close(fd)
    if any(contract.sha(raw) != delivery['sha256'][name] for name, raw in files.items()):
        return False
    hook = contract.read_json(files['hook.json'])
    if (not validator.is_valid(hook) or hook['case'] != case['case']
            or hook['levels'] != delivery['forces'] or set(hook['levels']) != set(meshes)):
        return False
    return all(check_csv(files[f'{name}.csv'], mesh) for name, mesh in meshes.items())
