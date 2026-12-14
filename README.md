<p align="center"><img src="docs/assets/noema.svg" width="76" height="76" alt=""></p>

<h1 align="center">Noema Components</h1>

<p align="center"><strong>NOEMA</strong> &nbsp;·&nbsp; Nested, Ontology-guided Engineering Methods Architecture</p>
<p align="center"><samp>68 components &nbsp; / &nbsp; 136 fixed cases &nbsp; / &nbsp; library format 2</samp></p>
<p align="center"><a href="https://github.com/blentry/noema">Core</a> &nbsp; / &nbsp; <strong>Components</strong> &nbsp; / &nbsp; <a href="https://github.com/blentry/noema-tui">Terminal viewer</a></p>

<p align="center">
  <strong>English</strong> · <a href="docs/i18n/README.zh-CN.md">简体中文</a> · <a href="docs/i18n/README.zh-TW.md">繁體中文</a> · <a href="docs/i18n/README.ja.md">日本語</a> · <a href="docs/i18n/README.ko.md">한국어</a><br>
  <a href="docs/i18n/README.es.md">Español</a> · <a href="docs/i18n/README.fr.md">Français</a> · <a href="docs/i18n/README.de.md">Deutsch</a> · <a href="docs/i18n/README.pt-BR.md">Português</a> · <a href="docs/i18n/README.ru.md">Русский</a>
</p>

---

**Reusable engineering methods, executable implementations and independent checks.**

This is the official local library for Noema. Each revision describes its inputs, outputs, assumptions and verification method. Clone the repository and point the server at its root to search the collection.

## Quick start

Set up the core first. Run these commands from the directory containing `noema/`. Skip registration if the server already uses this library. [Core](https://github.com/blentry/noema/blob/main/README.md)

```bash
git clone https://github.com/blentry/noema-components.git
codex mcp add noema -- "$PWD/noema/.venv/bin/noema-mcp" --library "$PWD/noema-components"
```

Open a new Codex session in an engineering project and try this comparison.

> Use Noema to compare battery energy on the same drive cycle with and without a 500 W accessory load. Which vehicle parameters are still missing?

`explore` separates missing facts from inputs that other components can supply. `discover` exposes schemas and `usage.examples`. Retrieve a sample with its full `blob` IRI. Noema keeps sample data separate from project facts. [Drive cycle](authoring/transport/car-cycle-energy/)

> [!NOTE]
> Search reads `library.json` and `components/`. Execution needs the runtime declared by the selected implementation. Full offline reproduction also requires a prepared kit. [Offline setup](docs/qualification/offline.md)

## Does storage lower the bill?

In this simulation a one-step delay moves charging into a more expensive interval. Both alternatives use the same feeder, load and settlement prices. The comparison uses power at the meter after operating limits and losses.

| Case | Storage on | Storage off | Savings |
| --- | ---: | ---: | ---: |
| [`half-hour-delay-capability-energy-guard`](authoring/earth/storage-inverter-grid/cases.json) | 124.50 | 60.50 | **−64.00** |

Storage costs about 64 more in this case. The calculation covers energy charges only. It excludes capital cost, degradation and demand charges.

[Storage on](authoring/earth/storage-inverter-grid/) · [Storage off](authoring/earth/storage-disabled-baseline/) · [Storage comparison](authoring/earth/storage-economic-comparison/) · [Budget check](authoring/earth/storage-cost-ceiling/)

## Methods across domains

| Example | What needs a fresh check |
| --- | --- |
| [Road and rail](authoring/transport/longitudinal-balance/) | A shared force balance works in both directions under constant mass. Continuous unloading changes the model. |
| [Instruments](authoring/integration/scientific-instrument/) | Check sensor identity, observation window and calibration range before reusing a fitted model. |
| [Heat pumps](authoring/building/boptest-building-energy-closed-loop/) | Compare power and comfort under the same weather and clock conditions. |
| [Water allocation](authoring/earth/water-exchange-certificate/) | A single counterexample rules out optimality over a price interval. The actual price can remain unknown. |
| [Motion control](authoring/motion/motion-verify/USAGE.md) | Replay one fixed controller against every specified plant and check the load-side response independently. |
| [Batch scheduling](authoring/earth/factory-batch-model/) | Reuse the linear solver and proof method from water allocation. Round a lower bound up only for integer costs. |

## Check the evidence

List the qualification groups and case IDs from the repository root without launching a solver.

```bash
python3 -I tools/verify_publication.py . --schedule
```

[library.json](library.json) · [freeze.json](docs/qualification/freeze.json) · [Case index](docs/qualification/basis.md) · [Offline setup](docs/qualification/offline.md)

`spec.json` declares the method, `cases.json` fixes examples, `check.py` checks a run and `oracle.py` compares it with a reference. Follow the studies below to inspect actual calls, reused work and evidence.

[Storage comparison](tools/campaign/natural_studies.py) · [Water allocation](tools/campaign/water_study.py) · [Batch scheduling](tools/campaign/factory_study.py) · [Heat pumps](tools/compare_policies.py) · [Motion control](tools/motion_study.py) · [Products](tools/accept_products.py)

Separate methods when they need independent use, replacement or verification. `publish` registers a project revision. `admit` records a separate decision after comparing existing knowledge. [Authoring guide](tools/campaign/README.md)

[Architecture](https://github.com/blentry/noema/blob/main/docs/architecture/README.md) · [MCP reference](https://github.com/blentry/noema/blob/main/docs/architecture/local-interfaces.md) · [Authoring guide](https://github.com/blentry/noema/blob/main/docs/architecture/knowledge-and-reuse.md) · [Evidence](https://github.com/blentry/noema/blob/main/docs/architecture/evidence-and-assessment.md)
