# Offline dependencies for building simulations

See the [offline instructions](../../../docs/qualification/offline.md) to rebuild the entire library. This directory records the versions, sources and digests needed to prepare the offline kit. Populate the local download directories `wheels/` and `native/` from the manifests.

## Verify dependencies

On Ubuntu 24.04 x86_64 with Python 3.12, obtain the Python distributions listed in `wheel-index.json` and `requirements.lock`. Use `native-assets.json` to obtain EnergyPlus 26.2.0 and 8.8.0. Match the filenames and directory layout in `SHA256SUMS`.

```bash
sha256sum -c SHA256SUMS
python3 -m venv .venv
.venv/bin/python -m pip install --no-index --find-links wheels --require-hashes -r requirements.lock
.venv/bin/python -m pip check
```

## Solvers and materials

| Workflow | Software or data source |
| --- | --- |
| Annual five-zone building simulation | `ENERGYPLUS_EXECUTABLE` defaults to `/opt/energyplus26/energyplus`. The simulation uses Chicago TMY3 weather data. |
| BESTEST 600 and 910 | `ENERGYPLUS_88_EXECUTABLE` defaults to `/opt/energyplus88/energyplus`. Both cases use Tucson weather data. |
| Heat pump and integrated closed loop | FMPy reads the BOPTEST FMU. The simulation resources include the matching Fortran runtime. The closed loop uses pinned policy source code. |
| Building spaces and pipe networks | IfcOpenShell reads IFC files. WNTR supplies the EPANET shared library. |

The [library manifest](../../../library.json) records digests for the source code, models and reference values of published components. The [workflow declarations](../../../tools/campaign/declaration.py) specify relative paths to entry points and resources. The runner reconstructs the corresponding files in a temporary directory.
