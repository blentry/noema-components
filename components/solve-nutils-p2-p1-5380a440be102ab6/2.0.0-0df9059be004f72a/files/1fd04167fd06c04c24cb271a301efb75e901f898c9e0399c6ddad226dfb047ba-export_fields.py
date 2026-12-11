"""Export solved fields on the supplied Gmsh node IDs from Nutils v9.1."""
import csv
import hashlib
from pathlib import Path

from nutils import function
import numpy as np


def mesh_nodes(mesh_file):
    lines = Path(mesh_file).read_text(encoding='ascii').splitlines()

    def section(name):
        start = lines.index('$'+name)
        return lines[start+2:start+2+int(lines[start+1])]

    coords = {}
    for line in section('Nodes'):
        n, x, y, _ = line.split()
        coords[int(n)] = float(x), float(y)
    tag_to_name = {int(tag): name.strip('"') for dim, tag, name in
                   (line.split(maxsplit=2) for line in section('PhysicalNames')) if dim == '2'}
    groups = {'solid': set(), 'fluid': set(), 'pressure': set()}
    for line in section('Elements'):
        _, kind, n_tags, *rest = map(int, line.split())
        if kind == 9:
            nodes = rest[n_tags:]
            target = tag_to_name[rest[0]]
            groups[target].update(nodes)
            if target == 'fluid':
                groups['pressure'].update(nodes[:3])
    return coords, groups


def sample_nodal(topo, geom_m, arguments, expressions, ids, coords):
    sample = topo.sample('bezier', 3)
    geometry, *data = sample.eval([geom_m, *expressions], arguments=arguments)
    if not len(ids):
        return [{} for _ in expressions]
    node_ids = sorted(ids)
    # The six degree-two interpolation points coincide with the mesh nodes.
    # Match via sorted integer coordinates, then verify the original coordinates.
    points = np.array([coords[n] for n in node_ids])
    scale = 1e9
    dtype = np.dtype([('x', '<i8'), ('y', '<i8')])
    def keys(array):
        return np.ascontiguousarray(np.rint(array*scale).astype('<i8')).view(dtype).ravel()
    geometrical_keys = keys(geometry)
    order = np.argsort(geometrical_keys, kind='stable')
    locations = np.searchsorted(geometrical_keys[order], keys(points))
    if np.any(locations >= len(order)):
        raise ValueError('some Gmsh nodes do not occur in the Nutils sample')
    selected = order[locations]
    if not np.allclose(geometry[selected], points, rtol=0, atol=1e-10):
        raise ValueError('Nutils sample geometry does not match the supplied Gmsh mesh')
    return [dict(zip(node_ids, values[selected], strict=True)) for values in data]


def export_level(*, output, level, mesh_file, topo, geom, args,
                 displacement=None, velocity=None, pressure=None, force=None):
    """Write one CSV and return its hook.json record. Evaluate an existing solution."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    coords, groups = mesh_nodes(mesh_file)
    header, columns, values = ['node_id'], [], {}
    if displacement is not None:
        solid_ids = groups['solid']
        d_domain = topo['solid']
        if velocity is not None:
            solid_ids = solid_ids | groups['fluid']
            d_domain = topo
        d, = sample_nodal(d_domain, geom/'m', args, (displacement/'m',), solid_ids, coords)
        header += ['dx_m', 'dy_m']
        columns += [{n: vector[k] for n, vector in d.items()} for k in range(2)]
        tip = topo.points['A'].sample('gauss', 1).eval(displacement, arguments=args)[0]/'mm'
        values.update({name: {'value': float(number), 'unit': 'mm'}
                       for name, number in zip(('tip_x', 'tip_y'), tip, strict=True)})
    if velocity is not None:
        u, p = sample_nodal(topo['fluid'], geom/'m', args, (velocity/'m/s', pressure/'Pa'), groups['fluid'], coords)
        header += ['vx_m_s', 'vy_m_s', 'p_Pa']
        columns += [{n: vector[k] for n, vector in u.items()} for k in range(2)]
        columns += [{n: p[n] for n in groups['pressure']}]
        drag_lift = function.eval(force, arguments=args)/'N/m'
        values.update({name: {'value': float(number), 'unit': 'N/m'}
                       for name, number in zip(('drag', 'lift'), drag_lift, strict=True)})
    if not columns:
        raise ValueError('export requires solved displacement or solved velocity, pressure and force')
    path = output/f'{level}.csv'
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        for node in sorted(set().union(*columns)):
            writer.writerow([node, *(format(col[node], '.17g') if node in col else '' for col in columns)])
    with Path(mesh_file).open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    return {'field': path.name, 'mesh_sha256': digest,
            'h_mm': {'coarse': 4.0, 'medium': 2.8, 'fine': 2.0}[level], 'values': values}
