"""Solve pinned steady-flow mesh levels with validated, restartable checkpoints."""

import fcntl
import os
import platform
import subprocess
import sys
import zipfile
import zlib
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

if __name__ == '__main__':
    import flow_contract as contract
else:
    from . import flow_contract as contract


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def notes(log_file, message):
    with open(log_file, 'a', encoding='utf-8', opener=log_opener) as stream:
        print(f'{stamp()} {message}', file=stream)


def log_opener(path, flags):
    return os.open(path, flags | os.O_NOFOLLOW, 0o600)


def require_workstation(job):
    flag = job.get('workstation_flag')
    if flag and not Path(flag).is_file():
        raise RuntimeError(f'CFD workstation is unavailable: {flag}')


def solve_mesh(case, mesh):
    # These are the project-supplied example and its point-value sampling helper.
    import export_fields
    import turek
    from nutils import function, matrix
    from nutils.SI import Density, Length, Velocity, Viscosity

    physical = case['physical']
    fluid = physical['fluid']
    domain = turek.Domain(
        channel_length=Length(f"{physical['channel_length_m']}m"),
        channel_height=Length(f"{physical['channel_height_m']}m"),
        cylinder_radius=Length(f"{physical['cylinder_radius_m']}m"),
        mesh_file=str(mesh),
    )
    material = turek.Fluid(
        density=Density(f"{fluid['density_kg_m3']}kg/m3"),
        viscosity=Viscosity(f"{fluid['viscosity_Pa_s']}Pa*s"),
        velocity=Velocity(f"{fluid['mean_inlet_m_s']}m/s"),
    )

    def sample(topo, geom, args, *, displacement, velocity, pressure, force):
        coords, groups = export_fields.mesh_nodes(mesh)
        u, p = export_fields.sample_nodal(
            topo['fluid'], geom/'m', args, (velocity/'m/s', pressure/'Pa'),
            groups['fluid'], coords,
        )
        velocity_ids = sorted(u)
        pressure_ids = sorted(groups['pressure'])
        drag_lift = function.eval(force, arguments=args)/'N/m'
        print(f'Sampled {len(velocity_ids)} velocity nodes and {len(pressure_ids)} pressure nodes')
        print(f'Total drag and lift (N/m): {drag_lift.tolist()}')
        return {
            'velocity_ids': np.asarray(velocity_ids, dtype=np.int64),
            'velocity': np.asarray([u[n] for n in velocity_ids]),
            'pressure_ids': np.asarray(pressure_ids, dtype=np.int64),
            'pressure': np.asarray([p[n] for n in pressure_ids]),
            'force': np.asarray(drag_lift),
        }

    with matrix.backend('scipy'):
        return turek.main(domain, solid=None, fluid=material, dynamic=None, post_solve=sample)



def solve_child(manifest_file, level, mesh_file, output):
    manifest = Path(manifest_file).read_bytes()
    case = contract.read_json(manifest)
    mesh = Path(mesh_file)
    digest = contract.sha(mesh.read_bytes())
    if digest != case['meshes'][level]['sha256']:
        raise ValueError(f'Mesh bytes differ from the manifest for {level}')
    print(f'[{stamp()}] Solving {level}, mesh sha256:{digest}', flush=True)
    Path(output).write_bytes(contract.pack(solve_mesh(case, mesh)))


def material_identity():
    here = Path(__file__).resolve()
    files = (here, *(here.with_name(name) for name in
                     ('flow_contract.py', 'export_fields.py', 'turek.py')))
    versions = {'Python': platform.python_version()}
    versions.update({name: version(name) for name in
                     ('noema', 'nutils', 'numpy', 'scipy', 'meshio', 'treelog', 'jsonschema')})
    return {
        'source_sha256': {name: contract.sha(file.read_bytes()) for name, file in
                          zip(('entry', 'contract', 'sampling', 'solver'), files, strict=True)},
        'versions': versions,
        'backend': 'scipy', 'blas_threads': 1, 'method': 'newton', 'tolerance': 1e-9,
    }


def checkpoint(raw, identity, mesh):
    header, payload = raw.split(b'\n', 1)
    metadata = contract.read_json(header)
    if metadata != {'identity': identity, 'payload_sha256': contract.sha(payload)}:
        raise ValueError('checkpoint identity or payload digest differs')
    arrays = contract.unpack(payload)
    contract.verify_arrays(arrays, mesh)
    return arrays


def solve_level(work, log_file, manifest, job, level, mesh, timeout):
    require_workstation(job)
    environment = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1',
                       MKL_NUM_THREADS='1', PYTHONUNBUFFERED='1')
    # The child reads a copy of the exact bytes already verified by the parent.
    with TemporaryDirectory(prefix=f'.{level}-', dir=work) as directory:
        staging = Path(directory)
        manifest_file = staging / 'case.json'
        mesh_file = staging / 'mesh.msh'
        data_file = staging / 'result.npz'
        manifest_file.write_bytes(manifest)
        mesh_file.write_bytes(mesh.raw)
        command = [sys.executable, str(Path(__file__).resolve()), str(manifest_file),
                   level, str(mesh_file), str(data_file)]
        notes(log_file, f'Run {level}, timeout {timeout:g} s: {command!r}')
        with open(log_file, 'ab', buffering=0, opener=log_opener) as stream:
            try:
                subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT,
                               env=environment, check=True, cwd=staging, timeout=timeout)
            except subprocess.TimeoutExpired as exc:
                notes(log_file, f'{level}: timeout after {timeout:g} s; child terminated')
                raise RuntimeError(f'{level} solve exceeded {timeout:g} s') from exc
        payload = data_file.read_bytes()
    return payload


def level_result(work, work_fd, log_file, manifest, job, level, mesh, timeout, identity):
    name = f'{level}.checkpoint'
    try:
        raw = contract.read_regular_at(work_fd, name)
        arrays = checkpoint(raw, identity, mesh)
    except FileNotFoundError:
        pass
    except (OSError, ValueError, TypeError, KeyError, EOFError, zipfile.BadZipFile, zlib.error) as exc:
        notes(log_file, f'{level}: ignoring invalid checkpoint ({exc}); solving again')
    else:
        notes(log_file, f'{level}: reusing validated checkpoint')
        return arrays
    payload = solve_level(work, log_file, manifest, job, level, mesh, timeout)
    arrays = contract.unpack(payload)
    contract.verify_arrays(arrays, mesh)
    header = contract.json_bytes({'identity': identity, 'payload_sha256': contract.sha(payload)})
    with TemporaryDirectory(prefix='.checkpoint-', dir=work) as directory:
        temporary = Path(directory) / 'checkpoint'
        with temporary.open('wb') as stream:
            stream.write(header)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, name, dst_dir_fd=work_fd)
        os.fsync(work_fd)
    notes(log_file, f'{level}: completed; checkpoint verified and committed')
    return arrays


def run(inputs, parameters, *, action_key):
    manifest, job = inputs['case_manifest'], inputs['job']
    case, meshes = contract.load_case(manifest, job)
    timeout = contract.positive(job.get('level_timeout_s', 300), 'level_timeout_s')
    material = material_identity()
    metadata = contract.flow_metadata(manifest, case)
    identity = {
        'format': metadata['format'], 'action': action_key,
        'manifest_sha256': metadata['manifest_sha256'], 'physical': case['physical'],
        'material': material,
    }
    root = contract.absolute_dir(job['work_dir'], exists=False)
    work = root / contract.sha(action_key.encode())
    work.mkdir(parents=True, exist_ok=True)
    work_fd = os.open(work, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(work_fd, fcntl.LOCK_EX)
        log_file = work / 'solver.log'
        notes(log_file, f'Noema action {action_key}; manifest sha256:{identity["manifest_sha256"]}')
        notes(log_file, f'Python executable {sys.executable}')
        notes(log_file, f'Materials and runtime {contract.json_bytes(material).decode().strip()}')
        notes(log_file, f'Level time limit {timeout:g} s')
        result = {}
        for level, mesh in meshes.items():
            level_identity = dict(identity, level=level, mesh_sha256=metadata['meshes'][level])
            arrays = level_result(work, work_fd, log_file, manifest, job, level, mesh, timeout,
                                  level_identity)
            result.update({f'{level}_{key}': value for key, value in arrays.items()})
        notes(log_file, 'All mesh levels validated')
        result['run_log'] = contract.byte_array(contract.read_regular_at(work_fd, 'solver.log'))
        result['metadata'] = contract.byte_array(contract.json_bytes(metadata))
        return {'flow': contract.pack(result)}
    finally:
        os.close(work_fd)


if __name__ == '__main__':
    solve_child(*sys.argv[1:])
