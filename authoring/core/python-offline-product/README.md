# Standalone Python programs for offline use

The builder accepts a source tree in `source` and build instructions in `request`. It requires no knowledge of cars, trains or heat pumps. Any tree that follows the format of the [two fixed examples](cases.json) can supply UTF-8 source files, resources and licenses. The builder packages them unchanged in a single `.pyz` file. The entry point is `__main__.py`. The program reads one JSON value from standard input and writes one JSON value to standard output. It runs on the local CPython 3.12.3 interpreter with the standard library. Use local materials of known origin because the builder executes the supplied program.

Set `request.filename` to a `.pyz` filename without a directory and `request.probe` to the input for a trial run. `report.value.archive_base64` contains the Base64-encoded archive bytes. `digest` identifies the archive. The `manifest` lists the sources, required environment, entry point, licenses and member digests. `observed` records the output from a separate process. The checker verifies each original file and reruns the program. The two qualification cases cover only packaging and resource access. Physical models require separate validation.

## Product acceptance

Run the following commands from the component repository root. Set `NOEMA_RUNTIME` to the offline runtime directory containing a prepared `env/building/bin/python`. The script registers the required drafts in a new project and leaves the shared library unchanged. To read from an existing staging library of the same version, append `--library /absolute/path/to/staging-library`.

```sh
work=$(mktemp -d)
../noema/.venv/bin/python -B tools/accept_products.py "$work"
```

Given the masses and build request, the [acceptance script](../../../tools/accept_products.py) uses the public MCP interface to find a two-step route. The [longitudinal model](../../transport/longitudinal-balance/README.md) supplies the source tree and the builder produces `wheel.pyz`. After stopping MCP, the script takes just the finished program into an empty directory and solves for acceleration with a different input. The same test run checks rejection of variable mass and [heat pump policy substitution](../../building/boptest-building-energy-closed-loop/README.md).

`acceptance.json` records route selection, execution, judgments, program digests and standalone run results separately. The delivery manifests are `solver/manifest.json` and `loop/manifest.json`. A manifest entry alone does not show that a file ran.

The finished program runs independently from any directory.

```sh
/usr/bin/python3 -I -S -B "$work/wheel.pyz" <<'JSON'
{"wheel_force_N":-1050,"resistance_N":50,"projection":0,"distance_m":5}
JSON
```

This example fixes the actual mass at 1000 kg and the equivalent rotating mass at 100 kg at build time. With a braking force of -1050 N, resistance of 50 N and inertial mass of 1100 kg, the acceleration is -1 m/s². Over 5 m, work at the wheels is -5250 J and positive work is 0 J. Supply `acceleration_mps2` instead of wheel force to solve for wheel force. The two inputs are mutually exclusive. Changing either mass requires regenerating the model and rebuilding the program.
