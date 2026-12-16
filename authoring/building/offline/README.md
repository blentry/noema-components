# Offline dependencies for building simulations

See the [runtime instructions](../../../docs/qualification/offline.md) and [current authoring commands](../../README.md) for component qualification and product replay. This directory records the versions, sources and digests needed to prepare the building runtime. Populate the local download directories `wheels/` and `native/` from the manifests.

## Verify dependencies

On Ubuntu 24.04 x86_64 with Python 3.12, obtain the Python distributions listed in `wheel-index.json` and `requirements.lock`. Use `native-assets.json` to obtain EnergyPlus 26.2.0 and 8.8.0. Match the filenames and directory layout in `SHA256SUMS`.

```bash
sha256sum -c SHA256SUMS
python3 -m venv .venv
.venv/bin/python -m pip install --no-index --find-links wheels --require-hashes -r requirements.lock
.venv/bin/python -m pip check
```

## Solvers and materials

| Process | Software or data source |
| --- | --- |
| Annual five-zone building simulation | `ENERGYPLUS_EXECUTABLE` defaults to `/opt/energyplus26/energyplus`. The simulation uses Chicago TMY3 weather data. |
| BESTEST 600 and 910 | `ENERGYPLUS_88_EXECUTABLE` defaults to `/opt/energyplus88/energyplus`. Both cases use Tucson weather data. |
| Heat pump and integrated closed loop | FMPy reads the BOPTEST FMU. The simulation resources include the matching Fortran runtime. The closed loop uses pinned policy source code. |
| Building spaces and pipe networks | IfcOpenShell reads IFC files. WNTR supplies the EPANET shared library. |

The [library manifest](../../../library.json) records published component identities and asset digests. Each component's `component.json` declares driver source, modules, resources, `entry_file`, runtime profile and native tool options. The driver stages those exact paths for execution. Register a prepared interpreter with `operate(operation="configure_runtime")` using `profile="building"` and its executable `python` path.
