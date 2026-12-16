<p align="center"><img src="docs/assets/noema.svg" width="76" height="76" alt="Noema logo"></p>

<h1 align="center">Noema Components</h1>

<p align="center"><strong>NOEMA</strong> &nbsp;·&nbsp; Nested, Ontology-guided Engineering Methods Architecture</p>
<p align="center"><samp>81 library entries &nbsp; / &nbsp; Explicit processes &nbsp; / &nbsp; Scoped checks</samp></p>
<p align="center"><a href="https://github.com/blentry/noema">Core</a> &nbsp; / &nbsp; <strong>Components</strong> &nbsp; / &nbsp; <a href="https://github.com/blentry/noema-tui">Terminal viewer</a></p>

<p align="center">
  <strong>English</strong> · <a href="docs/i18n/README.zh-CN.md">简体中文</a> · <a href="docs/i18n/README.zh-TW.md">繁體中文</a> · <a href="docs/i18n/README.ja.md">日本語</a> · <a href="docs/i18n/README.ko.md">한국어</a><br>
  <a href="docs/i18n/README.es.md">Español</a> · <a href="docs/i18n/README.fr.md">Français</a> · <a href="docs/i18n/README.de.md">Deutsch</a> · <a href="docs/i18n/README.pt-BR.md">Português</a> · <a href="docs/i18n/README.ru.md">Русский</a>
</p>

---

**Reusable engineering processes with their code, materials and verification methods.**

This optional library contains 81 entries with 154 declared cases. Each `noema.component/1` definition describes typed inputs and outputs, explicit process steps and scoped claims. Discovery returns candidates. The author or external AI selects the root component and the methods it calls.

| Entries | Definitions | Declared cases |
| --- | --- | --- |
| Domain components | 69 | 138 |
| Explicit studies | 8 | 0 |
| Ordinary methods | 4 | 16 |
| Total | 81 | 154 |

## Use the Library

Install the [core](https://github.com/blentry/noema) first. From the directory containing `noema/`, use Bash to clone this repository and try discovery in a new project.

```bash
git clone https://github.com/blentry/noema-components.git
mkdir -p example-project
noema/.venv/bin/noema open_project --project-root "$PWD/example-project" <<<'{"libraries":["noema-components"]}'
noema/.venv/bin/noema discover --project-root "$PWD/example-project" <<<'{"query":"longitudinal"}'
```

For MCP, point your client at `noema/.venv/bin/noema-mcp`. Call `open_project` with the engineering directory and the same `libraries` array, using absolute paths. A selected domain component needs the interpreter, native tools and data declared by its drivers. [Runtime and offline setup](docs/qualification/offline.md)

## Choose an Explicit Process

Use `open_project` to open the engineering directory, `discover` to find candidate components, and `advance` to start the one you selected. `mode="preview"` validates it without scientific execution. Inspect its ports, units, scope, sources and checks before supplying values.

For example, the [storage study](authoring/studies/storage-comparison/component.json) explicitly calls the storage simulation, disabled baseline and settlement comparison. Changing only settlement prices can reuse unchanged pure traces. Changing dispatch conditions requires the affected simulation to run again. An independent check determines what the comparison establishes for those inputs.

The eight [study definitions](authoring/studies/) cover that storage comparison, [water allocation](authoring/studies/water-study/component.json), [batch scheduling](authoring/studies/factory-study/component.json), [instrument calibration](authoring/studies/instrument-study/component.json), [motion control](authoring/studies/motion-control/component.json), [held-input propagation](authoring/studies/held-sequence/component.json), [heat-pump comparison](authoring/studies/heat-pump-comparison/component.json) and [standalone Python production](authoring/studies/python-production/component.json). Each declares its calls and checks in the same format and has no separate fixed cases.

Ordinary methods cover [integer affine certificates](authoring/methods/integer-affine/component.json), [finite-population inference](authoring/methods/finite-population/component.json), [measurement guard bands](authoring/methods/measurement-guard-band/component.json) and [OWL 2 DL inference](authoring/semantics/owl2dl-inference/component.json). Methods and vocabulary materials live under `authoring/` with their declared implementations, resources and cases.

## Domain Coverage

| Domain | Representative work and limits |
| --- | --- |
| Transport | Longitudinal balance and drive-cycle energy, with mass and protocol assumptions. |
| Energy and water | Storage costs, network operation, water conservation and finite-horizon allocation. |
| Buildings | Energy simulation, control policies, clock faults and comfort criteria. |
| Motion control | Plant mapping, controller design, held-input propagation and independent replay. |
| Measurement | Acquisition, calibration, observation windows and uncertainty. |
| Manufacturing | Explicit finite linear models, integer scheduling and independent bounds. |
| Software and data | Requirements, digital toolchains, file transformations and checked delivery. |
| Health and field models | Signal analysis, numerical fields and model-specific applicability checks. |

[Case and evidence guide](docs/qualification/basis.md) · [Domain sources](docs/research/process-component-review/sources.md)

## Check Qualification

Select the component's `id` and `revision` from `discover`. Pass that pair as `arguments.component` to `operate` with `operation="qualify"`. Use each case's `run` ID with `inspect` to review its events, checks, reference materials and recorded environment. See the [qualification commands](authoring/README.md#qualify-a-fixed-component).

`status="completed"` records process completion. Claims separately report `pass`, `fail`, `conditional`, `unknown` or `conflict`. A fixed case may expect a failure or unknown result when that is the scientifically correct answer. Preserve those distinctions when reviewing evidence.

Use `operate` for `define`, `qualify`, `publish`, `extract`, `deliver`, `export_bundle`, `import_bundle`, `material`, `configure_runtime`, `inspect_lead`, `select_lead` and `recheck`. Lead selection explicitly records a reference, method or evidence use. Transferred sources and evidence retain their scope and require applicable assessment in the receiving project. Deliveries include declared dependency licenses. Keep all upstream source and attribution notices.

[Process definitions](https://github.com/blentry/noema/blob/main/docs/architecture/processes.md) · [Interfaces](https://github.com/blentry/noema/blob/main/docs/architecture/local-interfaces.md) · [Evidence](https://github.com/blentry/noema/blob/main/docs/architecture/evidence-and-assessment.md)
