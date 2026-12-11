"""Read planar Gmsh 2.2 P2 solid triangles and their tagged clamp."""
from collections import Counter
from dataclasses import dataclass
from math import hypot, isfinite


@dataclass
class SolidMesh:
    coordinates: dict
    cells: list
    clamped: set
    nutils_mesh: bytes

    def probe_node(self, xy):
        found = [node for node, point in self.coordinates.items()
                 if max(abs(point[k] - xy[k]) for k in range(2)) <= 1e-12]
        if len(found) != 1:
            raise ValueError(f'Expected one solid mesh node at {xy}, found {len(found)}')
        return found[0]


def read_solid(raw, solid_name, support):
    lines = raw.decode('ascii').splitlines()
    if lines[lines.index('$MeshFormat') + 1] != '2.2 0 8':
        raise ValueError('Expected ASCII Gmsh 2.2 with 8-byte floats')

    def section(name):
        start = lines.index('$' + name) + 1
        end = start + 1 + int(lines[start])
        if lines[end] != '$End' + name:
            raise ValueError(f'Malformed Gmsh section {name}')
        return lines[start + 1:end]

    groups = {}
    for line in section('PhysicalNames'):
        dim, tag, name = line.split(maxsplit=2)
        groups[int(dim), name.strip('"')] = int(tag)
    solid_tag = groups[2, solid_name]
    cells, triangle_rows, tagged_edges = [], [], {}
    for line in section('Elements'):
        _, kind, n_tags, *tail = map(int, line.split())
        if n_tags == 0:
            continue
        physical = tail[0]
        nodes = tuple(tail[n_tags:])
        if kind in (2, 9) and physical == solid_tag:
            if kind != 9 or len(nodes) != 6 or len(set(nodes)) != 6:
                raise ValueError('Solid triangles must have six distinct P2 nodes')
            cells.append(nodes)
            triangle_rows.append(line)
        elif kind == 8 and len(nodes) == 3:
            edge = tuple(sorted(nodes[:2])) + nodes[2:]
            tagged_edges.setdefault(physical, set()).add(edge)

    edges = Counter(tuple(sorted((cell[a], cell[b]))) + (cell[m],)
                    for cell in cells for a, b, m in ((0, 1, 3), (1, 2, 4), (2, 0, 5)))
    required = {node for cell in cells for node in cell}
    coordinates, node_rows = {}, []
    for line in section('Nodes'):
        node, x, y, z = line.split()
        node = int(node)
        if node in required:
            if node in coordinates or float(z) != 0 or not all(map(isfinite, map(float, (x, y)))):
                raise ValueError(f'Invalid planar node {node}')
            coordinates[node] = float(x), float(y)
            node_rows.append(line)
    if coordinates.keys() != required:
        raise ValueError('Missing solid nodes in the original mesh')
    exterior = {edge for edge, count in edges.items() if count == 1}
    if 'boundary_tag' in support:
        tagged = tagged_edges[groups[1, support['boundary_tag']]]
        clamp_edges = exterior & tagged
        if any(edges[edge] > 1 for edge in tagged):
            raise ValueError('Clamp tag includes an interior solid edge')
    else:
        cx, cy = support['center_m']
        radius = support['radius_m']
        on_circle = {node for node, (x, y) in coordinates.items()
                     if abs(hypot(x - cx, y - cy) - radius) <= 1e-10}
        clamp_edges = {edge for edge in exterior if on_circle.issuperset(edge)}
    if 'exposed_tag' in support:
        exposed = exterior & tagged_edges[groups[1, support['exposed_tag']]]
        if exposed != exterior - clamp_edges:
            raise ValueError('Clamp and exposed tags must cover disjoint parts of the solid boundary')
    if not cells or not clamp_edges:
        raise ValueError('Missing solid triangles or clamped exterior edges')
    clamped = {node for edge in clamp_edges for node in edge}
    # Keep the original geometry and IDs. Nutils sees the clamp as an exterior
    # boundary once it receives only the selected solid triangles.
    clamp_tag = max(tag for tag in groups.values()) + 1
    first_id = max(int(row.split()[0]) for row in triangle_rows) + 1
    clamp_rows = [f'{i} 8 2 {clamp_tag} {clamp_tag} {a} {b} {c}'
                  for i, (a, b, c) in enumerate(sorted(clamp_edges), start=first_id)]
    element_rows = clamp_rows + triangle_rows
    mesh = '\n'.join([
        '$MeshFormat', '2.2 0 8', '$EndMeshFormat',
        '$PhysicalNames', '2', f'1 {clamp_tag} "fixed_support"',
        f'2 {solid_tag} "{solid_name}"', '$EndPhysicalNames',
        '$Nodes', str(len(node_rows)), *node_rows, '$EndNodes',
        '$Elements', str(len(element_rows)), *element_rows, '$EndElements', '',
    ]).encode('ascii')
    return SolidMesh(coordinates, cells, clamped, mesh)
