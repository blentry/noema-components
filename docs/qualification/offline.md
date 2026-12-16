# Local Runtime and Offline Qualification

Noema runs locally with explicitly supplied code, files and runtimes. Prepare the dependencies of the selected component before disconnecting. A clone of the library supplies component definitions and declared assets. Native solvers and Python distributions have their own installation and license requirements.

## Prepare a Runtime

Read each selected `component.json` and its drivers. Python drivers identify source, modules, resources, interpreter and package requirements. Command drivers identify executables, options, environment and declared outputs. CWL drivers identify a local workflow and its required files.

Register an installed interpreter with the project's `configure_runtime` operation. Supply `profile` and an executable `python` path. A driver can select it using `runtime="profile:NAME"`. Record actual interpreter and package identities when evaluating a result.

The qualification and replay tools accept `--runtime-root` for a directory containing `env/NAME/bin/python`. Use repeatable `--runtime NAME=/absolute/path/to/python` arguments for explicit profile choices. Register `semantic` when selecting the OWL method. This profile requires Owlready2 0.51, RDFLib 7.6.0 and JDK 17 with source-file launch support. Native tools are selected by each driver's declared tool variables, such as `ENERGYPLUS_EXECUTABLE` and `MF6_EXE`. The ASIC demonstrator also requires `NOEMA_ASIC_ROOT` pointing at its verified installation.

For an offline environment, obtain the required distributions, native tools and datasets in advance. Verify their declared digests. Preserve source records, upstream notices and dependency licenses.

## Qualify the Selected Revision

Use `open_project` to select the engineering directory and libraries. Discover candidates, inspect the selected definition and use its exact ID and revision. Run `operate` with `operation="qualify"` and that component reference.

Inspect the case results and actual run records. Confirm the inputs, code, source materials, reference calculations, outputs and checks. Verify expected failure and unknown scenarios as carefully as passing scenarios. A listed case or a successful publication is insufficient to establish qualification.

The library qualification tool also calls `recheck` on each completed case. The report includes `integrity` with the verified step count and any issues. The tool rejects a case if reassessment fails, changes its conclusions or reexecutes the scientific method. Use a fresh engineering directory for an independent repeat. A retry of the same request in the same directory returns the recorded execution.

## Exchange and Delivery

`export_bundle` writes a `noema.bundle/1` directory containing selected components, pinned dependencies, optional run records and a file digest inventory. `import_bundle` verifies that inventory before installing the component packages.

`deliver` writes the selected implementation group and its required dependency licenses. Test a delivered program with its documented local runtime and supplied inputs. Record the resulting outputs and checks independently of the server session.

## Record the Evidence

Keep the exact component and Program identities, input sources, environment, logs, artifacts, events, judgments and qualification results together. Report failed attempts and incomplete work accurately. A failed run retains diagnostic value but cannot supply a passing case receipt.

The library contains 81 entries and 154 declared cases. The 69 domain components supply 138 cases and the four ordinary methods supply 16. The eight studies declare no separate cases. Use the [study and product commands](../../authoring/README.md#run-the-declared-studies) to check their composed behavior in the selected runtime.

[Qualification basis](basis.md) · [Drivers](https://github.com/blentry/noema/blob/main/docs/architecture/drivers.md) · [Interfaces](https://github.com/blentry/noema/blob/main/docs/architecture/local-interfaces.md)
