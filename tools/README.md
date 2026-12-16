# Component Library Tools

Author declarations live in `authoring/<domain>/<name>/component.json` and use
`noema.component/1`. Builds read only these declarations. Scientific source files,
case fixtures, independent checkers, and reference materials remain next to each
declaration.

Use the Python environment containing the current Noema core.

```bash
../noema/.venv/bin/python -B tools/build_library.py /tmp/library --manifest /tmp/build.json
../noema/.venv/bin/python -B tools/verify_publication.py /tmp/library
../noema/.venv/bin/python -B tools/qualify_library.py /tmp/project /tmp/library --runtime-root /path/to/runtime
```

The default build contains the original 69 scientific components and 138 fixed
cases. `--component KEY` selects a component and its explicit dependencies.
`--include-studies`, `--include-semantics`, and `--include-methods` add the separately
authored study, ontology-inference, and mathematical-method components.

`--runtime-root` explicitly registers interpreters from `env/<profile>/bin/python`
in the new project. Python versions and declared package versions are verified by
each driver. Native executables remain explicit driver tools and must be available
in the execution environment. The `offline_python.py`, `offline_native.py`,
`offline_mf6.py`, and `offline_asic.py` builders preserve the domain runtimes.

Use `--runtime semantic=/absolute/path/to/python` to register an explicitly
selected interpreter in addition to those under `--runtime-root`. The semantic
profile requires Owlready2 0.51, RDFLib 7.6.0 and JDK 17 source-file launch support.
Native tools can be selected through the environment variables declared in the
component drivers. Set `NOEMA_ASIC_ROOT` and `MF6_EXE` for the prepared ASIC and
MODFLOW installations.

Build the study components before running their acceptance scripts.

```bash
../noema/.venv/bin/python -B tools/build_library.py /tmp/studies --include-studies
../noema/.venv/bin/python -B tools/accept_studies.py /tmp/study-project /tmp/studies --runtime-root /path/to/runtime
../noema/.venv/bin/python -B tools/accept_products.py /tmp/products-project /tmp/studies --runtime-root /path/to/runtime
../noema/.venv/bin/python -B -m unittest discover -s tools -p test_library.py
```

`seal.py LIBRARY DESTINATION` copies only the published package closure and writes
a byte inventory. `replay.py LIBRARY PROJECT` verifies that closure and executes
the declared qualification cases. Both tools accept only the current format.

Run `python3 -I tools/audit_qualification.py LIBRARY PROJECT` after a complete
qualification. This standard-library audit opens the ledger read-only and checks
the package bytes, case inputs, Program snapshots, observed checker results and
reassessed judgments against `PROJECT/qualification.json`. It requires one run
per declared case. The study scripts check the composed processes separately.

Run every scientific source suite, including cross-component and vocabulary
resource checks, in its prepared runtime. `--noema-source` selects the current
core package before any installed package. The runner preserves the chosen
virtual environment's interpreter path and records each suite's actual count.

```bash
../noema/.venv/bin/python -B tools/regressions.py /path/to/runtime /tmp/regressions \
  --core-python "$PWD/../noema/.venv/bin/python" --noema-source "$PWD/../noema/src"
```

The original scientific `cases.json` files remain regression fixtures for domain
tests. Executable qualification uses the cases and original oracle drivers fixed
inside `component.json`. Reference files are staged only for their declared
checker or oracle nodes.
