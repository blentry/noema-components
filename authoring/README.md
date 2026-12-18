# Explicit Engineering Components

Each `component.json` is a `noema.component/1` definition containing typed inputs and outputs, declared process steps, scoped claims and fixed cases. Its drivers name the actual code, modules, resources and runtime requirements. Choose the root component and methods explicitly. Text, concept and relation searches return deterministic compact candidate pages with `offset` and `limit`, up to 100 items per page. Each `match` records the normalized query, contributing descriptors, rank and exact filters. Optional `metadata.aliases` adds multilingual terms for the same component.

Inspect the chosen component with `inspect(component=ref, libraries=[...])` to read its full definition, typed IR and assets. `advance(detail=True)` returns the full canonical result for tool integrations. Its compact default includes record pointers, and `detail` leaves idempotency unchanged.

Preview uses runtime binding and control semantics without scientific execution or changes to answers, caches or material state. Missing inputs and choices, deferred computed results and errors remain separate. Inputs are consumed only on the selected branch. Explicit invalid values are errors, and `None` is a supplied value subject to the schema.

## Method Reuse

Slot mappings use `{"inputs":{slot:offered},"outputs":{slot:offered}}`. Identity completion must produce total bijections. Preserve units, protocols, source constraints and proof responsibilities when renaming ports. Conversions require explicit process steps.

`extract` selects an actual completed invocation using `invocation="root"` or a recorded nested frame path. It recursively pins the selected methods and their sources. `open_methods` uses exact local paths, including nested call paths, with no numeric positions. `open_inputs` removes each selected default and its source together, so new observations can carry their own provenance. Inspect and qualify the resulting draft for its intended use.

## Run the Declared Studies

Run these commands from the component repository root with the matching Noema development interpreter. Set `PROJECT` to the engineering directory, `LIBRARY` to a library containing the selected revisions and `RUNTIME` to the prepared directory containing `env/PROFILE/bin/python`.

```bash
../noema/.venv/bin/python -B tools/accept_studies.py "$PROJECT" "$LIBRARY" --runtime-root "$RUNTIME"
```

The [study acceptance driver](../tools/accept_studies.py) selects the declared storage, instrument, factory, water, held-sequence and motion studies. It writes `acceptance.json` and records actual run IDs, events, checks and reuse. Sources and assumptions retain their conditions. A price observation supplied by an author does not become an authenticated measurement.

For independent Python and heat-pump products, use a separate project directory.

```bash
../noema/.venv/bin/python -B tools/accept_products.py "$PRODUCT_PROJECT" "$LIBRARY" --runtime-root "$RUNTIME"
```

The [product acceptance driver](../tools/accept_products.py) writes `products.json`, a standalone Python archive and two independently replayed heat-pump products. These composed checks are separate from fixed-case qualification.

## Qualify a Fixed Component

```bash
../noema/.venv/bin/python -B tools/qualify_library.py "$QUALIFICATION_PROJECT" "$LIBRARY" \
  --component longitudinal-balance --runtime-root "$RUNTIME"
```

Replace `longitudinal-balance` with the selected component's `metadata.key` or ID. The driver resolves its content revision and runs `operate(operation="qualify")`. Inspect the case inputs, scientific references, checker observations and run findings. A negative domain verdict can be the correct result of a passing qualification case. Final release-wide qualification must use the final frozen definitions, assets and core.

## Deliver Declared Files

Open the project with the library configured. Inspect a discovered candidate, then use its exact `{id, revision}` reference as `chosen`. The following example exports the selected held-input transition's `transition` group. `project`, `library` and `destination` are absolute local paths supplied by the caller.

```python
from noema import api

api.open_project(project, libraries=[library])
delivery = api.operate(
    project,
    operation="deliver",
    arguments={"component": chosen, "group": "transition", "destination": destination},
)
```

Use `group="bench"` for `motion-verify`, `group="balance"` for `longitudinal-balance`, `group="policy"` for either heat-pump policy and `group="loop"` for the closed-loop building component. Each selection must use the corresponding component reference.

`delivery.json` contains `groups`, `files` and pinned component identities. Each group records its entry point, function, environment and license. Dependencies retain their declared paths and notices. A delivered template is code and material for new execution. A run's generated model, bound parameters and observations must be supplied separately when required.

## Inspect Sources and Evidence

Use `inspect` with a run ID to read events, questions, artifacts and judgments. Use `operate` with `material` to read an artifact. Workspace leads are explicitly inspected and selected through `inspect_lead` and `select_lead`. Reference or evidence selection preserves its original source, scope, conditions and simulation mode. Applying it to a receiving claim requires an applicable assessment.

[Qualification basis](../docs/qualification/basis.md) · [Runtime setup](../docs/qualification/offline.md) · [Core interfaces](https://github.com/blentry/noema/blob/main/docs/architecture/local-interfaces.md)
