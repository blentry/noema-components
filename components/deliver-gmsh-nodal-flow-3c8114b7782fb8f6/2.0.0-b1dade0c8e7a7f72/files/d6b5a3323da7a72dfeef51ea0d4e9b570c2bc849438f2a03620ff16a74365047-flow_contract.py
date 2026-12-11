"""Shared input and artifact contract for the steady channel flow components."""

import hashlib
import io
import json
import math
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import numpy as np


FIELD_UNITS = {'vx_m_s': 'm/s', 'vy_m_s': 'm/s', 'p_Pa': 'Pa'}
FORCE_UNITS = {'drag': 'N/m', 'lift': 'N/m'}
FORMAT = 'noema.steady-nodal-flow.v2'
ARRAY_KEYS = ('velocity_ids', 'velocity', 'pressure_ids', 'pressure', 'force')
BOUNDARIES = ('inlet', 'outlet', 'wall', 'cylinder', 'structure')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, allow_nan=False) + '\n').encode()


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f'Duplicate JSON key: {key}')
        obj[key] = value
    return obj


def invalid_constant(value):
    raise ValueError(f'Invalid JSON number: {value}')


def read_json(raw):
    if not isinstance(raw, bytes):
        raise ValueError('Expected a pinned local JSON blob')
    return json.loads(raw, object_pairs_hook=unique_object, parse_constant=invalid_constant)


def positive(value, label):
    if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
        raise ValueError(f'{label} must be a finite positive number')
    return value


def absolute_dir(value, *, exists=True):
    path = Path(value)
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError(f'Expected an absolute directory without symlinks: {value}')
    if exists and not path.is_dir():
        raise ValueError(f'Directory does not exist: {path}')
    return path


def mesh_parts(value):
    if not isinstance(value, str) or '\\' in value or '\x00' in value:
        raise ValueError(f'Invalid mesh path: {value!r}')
    path = PurePosixPath(value)
    if any(part in ('', '.', '..') for part in value.split('/')) or path.suffix.lower() != '.msh':
        raise ValueError(f'Expected a relative .msh path inside input_dir: {value!r}')
    return path.parts


def read_regular_at(directory_fd, name):
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory_fd)
    with os.fdopen(fd, 'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError(f'Expected a regular file: {name}')
        return stream.read()


def read_mesh(root, relative):
    # Descend from the input root, without following a symlink at any level.
    parts = mesh_parts(relative)
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(root, flags)
    try:
        for part in parts[:-1]:
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        return read_regular_at(fd, parts[-1])
    finally:
        os.close(fd)


@dataclass
class Mesh:
    raw: bytes
    coords: dict
    velocity_ids: list
    pressure_ids: list
    edges: dict


def parse_mesh(raw):
    lines = raw.decode('ascii').splitlines()

    def section(name):
        marker = lines.index('$' + name)
        count = int(lines[marker+1])
        end = marker+2+count
        if count < 0 or lines[end] != '$End' + name:
            raise ValueError(f'Invalid Gmsh section: {name}')
        return lines[marker+2:end]

    if lines[:3] != ['$MeshFormat', '2.2 0 8', '$EndMeshFormat']:
        raise ValueError('Expected ASCII Gmsh 2.2')
    names = {}
    for row in section('PhysicalNames'):
        dim, tag, label = row.split(maxsplit=2)
        names[int(dim), int(tag)] = label.strip('"')
    coords = {}
    for row in section('Nodes'):
        n, x, y, _ = row.split()
        coords[int(n)] = float(x), float(y)
    velocity_ids, pressure_ids = set(), set()
    edges = {name: [] for name in BOUNDARIES}
    for row in section('Elements'):
        _, kind, n_tags, *values = map(int, row.split())
        if kind == 9 and n_tags and names.get((2, values[0])) == 'fluid':
            nodes = values[n_tags:]
            if len(nodes) != 6:
                raise ValueError('Unexpected quadratic triangle connectivity')
            velocity_ids.update(nodes)
            pressure_ids.update(nodes[:3])
        if kind == 8 and n_tags and (name := names.get((1, values[0]))) in edges:
            nodes = values[n_tags:]
            if len(nodes) != 3:
                raise ValueError('Unexpected quadratic edge connectivity')
            edges[name].append(nodes)
    if not velocity_ids or not all(edges.values()) or not velocity_ids <= coords.keys():
        raise ValueError('Missing fluid nodes or required boundaries')
    if any(n not in velocity_ids for group in edges.values() for edge in group for n in edge):
        raise ValueError('Boundary node is outside the fluid field')
    if not np.isfinite([coords[n] for n in velocity_ids]).all():
        raise ValueError('Non-finite fluid mesh coordinates')
    return Mesh(raw, coords, sorted(velocity_ids), sorted(pressure_ids), edges)


def load_case(manifest, job):
    case = read_json(manifest)
    if not isinstance(case, dict) or case.get('stationary') is not True:
        raise ValueError('Expected a stationary case')
    if not isinstance(case.get('case'), str) or not case['case'].strip():
        raise ValueError('Expected a case identifier')
    if case.get('quantities') != FORCE_UNITS:
        raise ValueError('Case quantities must specify drag and lift in N/m')
    physical = case['physical']
    for name in ('channel_length_m', 'channel_height_m', 'cylinder_radius_m'):
        positive(physical[name], name)
    for name in ('density_kg_m3', 'viscosity_Pa_s', 'mean_inlet_m_s'):
        positive(physical['fluid'][name], name)
    levels = case.get('meshes')
    if not isinstance(levels, dict) or not levels:
        raise ValueError('Expected at least one mesh level')
    root = absolute_dir(job['input_dir'])
    level_names = set()
    meshes = {}
    for level, details in levels.items():
        if re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,63}', level) is None:
            raise ValueError(f'Invalid mesh level name: {level!r}')
        if level.casefold() in level_names:
            raise ValueError(f'Duplicate mesh level name: {level}')
        level_names.add(level.casefold())
        positive(details['h_mm'], f'{level} h_mm')
        raw = read_mesh(root, details['path'])
        if sha(raw) != details['sha256']:
            raise ValueError(f'Mesh digest differs for {level}')
        meshes[level] = parse_mesh(raw)
    return case, meshes


def pack(arrays):
    buffer = io.BytesIO()
    np.savez_compressed(buffer, **arrays)
    return buffer.getvalue()


def unpack(raw):
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        if len(set(archive.files)) != len(archive.files):
            raise ValueError('Duplicate arrays in flow data')
        return {key: archive[key] for key in archive.files}


def byte_array(raw):
    return np.frombuffer(raw, np.uint8)


def array_bytes(array):
    if array.ndim != 1 or array.dtype != np.uint8:
        raise ValueError('Expected a byte array')
    return array.tobytes()


def verify_arrays(arrays, mesh):
    if set(arrays) != set(ARRAY_KEYS):
        raise ValueError('Unexpected arrays in level data')
    for key, ids in (('velocity_ids', mesh.velocity_ids), ('pressure_ids', mesh.pressure_ids)):
        actual = arrays[key]
        if actual.dtype.kind not in 'iu' or not np.array_equal(actual, ids):
            raise ValueError(f'Incorrect {key} for the mesh')
    for key, shape in (('velocity', (len(mesh.velocity_ids), 2)),
                       ('pressure', (len(mesh.pressure_ids),)), ('force', (2,))):
        values = arrays[key]
        if values.shape != shape or values.dtype.kind != 'f' or not np.isfinite(values).all():
            raise ValueError(f'Invalid {key} array')


def flow_metadata(manifest, case):
    return {
        'format': FORMAT, 'manifest_sha256': sha(manifest),
        'meshes': {level: details['sha256'] for level, details in case['meshes'].items()},
        'field_units': FIELD_UNITS, 'force_units': FORCE_UNITS,
    }
