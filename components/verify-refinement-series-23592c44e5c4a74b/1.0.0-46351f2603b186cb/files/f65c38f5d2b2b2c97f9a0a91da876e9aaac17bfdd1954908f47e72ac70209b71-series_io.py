"""File formats shared by the quadratic-solid series components."""
import csv
import hashlib
from io import BytesIO, StringIO
import json
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

FIELD_HEADER = ['node_id', 'dx_m', 'dy_m']


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def json_bytes(value):
    return (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode()


def zip_bytes(files):
    stream = BytesIO()
    with ZipFile(stream, 'w', compression=ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
    return stream.getvalue()


def read_zip(raw):
    with ZipFile(BytesIO(raw)) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError('Repeated member in series ZIP')
        return {name: archive.read(name) for name in names}


def levels(recipe):
    records = sorted(recipe['levels'].items(), key=lambda item: item[1]['h_mm'], reverse=True)
    previous = float('inf')
    for name, level in records:
        if not re.fullmatch(r'[A-Za-z0-9_-]+', name):
            raise ValueError(f'Invalid level name: {name}')
        if not 0 < level['h_mm'] < previous:
            raise ValueError('Mesh sizes must be positive and strictly decreasing')
        previous = level['h_mm']
    if not records:
        raise ValueError('Empty mesh series')
    return records


def field_csv(nodes, displacement):
    stream = StringIO(newline='')
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(FIELD_HEADER)
    for node in sorted(nodes):
        writer.writerow((node, *(format(value, '.17g') for value in displacement[node])))
    return stream.getvalue().encode()


def read_field(raw):
    reader = csv.reader(StringIO(raw.decode(), newline=''))
    if next(reader, None) != FIELD_HEADER:
        raise ValueError('Unexpected displacement field header')
    result = {}
    for node, dx, dy in reader:
        node = int(node)
        if node in result:
            raise ValueError(f'Repeated field node: {node}')
        result[node] = float(dx), float(dy)
    return result
