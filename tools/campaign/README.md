# Authoring and qualifying a component batch

Run these commands from the root of the component repository. Set `py` to a Python interpreter with the matching Noema core and MCP dependencies installed. Keep projects, reports and the staging library outside the checkout.

## Write a declaration

In each `spec.json`, `component` is a stable IRI. The revision graph IRI is `component:version`. The core `draft-component` tool takes a `spec` and returns `document`, `component` and `graph`. This example drafts a component that decomposes a goal into input requirements. It has no execution entry point yet.

```json
{
  "component": "urn:example:compare",
  "version": "1",
  "scope": "Both bills cover the same billing period and use the same currency.",
  "promise": "Calculate the cost difference between two options.",
  "verification": "Check the bills line by line over the same time window, then verify the difference.",
  "inputs": [
    {"name": "actual", "concept": "urn:example:Bill"},
    {"name": "baseline", "concept": "urn:example:Bill"}
  ],
  "outputs": [{"name": "difference", "concept": "urn:example:Difference"}]
}
```

Input names must be unique among inputs, and output names among outputs. Use `fields` to constrain fields within an object, as in `{"pointer":"/value/distance_km","unitCode":"km","valueType":"number"}`. To expose a field as a separate output port, set `projectFrom` to the primary output name and `pointer` to the field's location. The function only needs to return the primary output.

`sameSourceAs` and `differentFromPort` refer to another port in the same direction. `requireActivity`, `requiredComponent` and `requiredGraph` constrain the origin of a delivered value. A fixed value cannot satisfy a requirement for an activity.

For an ordinary project, first pin the source code with `blob`. In `execution`, set `mode: "bound"`, `source`, `function` and, optionally, `parameters`. Use the entire `ref` returned by `blob(file=...)` as `source`, including the `urn:noema:blob:sha256:` prefix. Specify the checker in `execution.checker` using the same contract. The function takes named inputs and parameters and returns named outputs. The checker receives the inputs and primary output and returns a Boolean. Pass the draft's `document` to `publish(kind="knowledge", ...)` to make it available in the project.

### Describe the ports and their use

Every input and output port in this batch has a `schema` written in JSON Schema 2020-12. Use `description` to tell readers how to supply a value. Use `properties`, `required`, `items`, numeric bounds and other constraints to specify the JSON structure. Keep semantic declarations in `fields` without duplicating structural types or inclusive bounds. `usage.examples` draws on the fixed inputs and their rationale in `cases.json` and returns material IRIs. The validator never fills in example values or applies `default` annotations.

Define a schema inline on the port if only that port uses it. Store shared schemas in `tools/campaign/schemas/*.json` or in `schemas/*.json` under a component directory. On the port, specify only `"schema": {"$ref": "urn:noema:blob:sha256:<full-digest>"}`. Compute the digest over the raw file bytes. `catalog.load` verifies and expands the reference. The component graph pins the original bytes with `usesSource` and embeds the resolved content in the port's `schema`. A schema can use local references such as `#/$defs/...`. See the schemas for a [bounded linear program](schemas/FiniteLinearProgram.json) and a [heat pump control request](schemas/HeatPumpControlRequest.json).

Batch declarations also need a `key`, a `group`, domain references, resources, regression tests and qualification settings. `dependencies` maps declaration keys to exact revision graphs. `calls` specifies the calls to make, and `imports` selects material groups from upstream `exports`. The `delivery` declaration lists the entry point, function, license, environment, files and dependency groups available for delivery.

Process components use `request` and `report` as their primary ports. The runner passes extra inputs to `run` by local port name. Both the runtime checker and the qualification checker receive `request`, `result` and the additional named inputs.

### Declare execution effects

Every declaration in this batch specifies the effect of the entire workflow in the top-level `effect` field. The core compiles it into an `n:effect` string on the component. Declare the runtime check and the qualification comparison separately. Process components use `execution.checkerEffect` and `qualification.effect`. Bound functions use `execution.checker.effect` and `qualification.checker.effect`. Batch validation rejects any declaration that understates the effects of a nested call or check.

| Value | Use in this batch |
| --- | --- |
| `pure` | Computes from the supplied data and pinned materials. It may run solvers in a temporary directory, build data files and return results. |
| `read` | Reads a file from a location specified by the caller. Both IFC workflows and their runtime checks open `ifc_path`. |
| `external` | Hands work to an external party, starts a local listening service or runs a program supplied by the user. Both the offline application build and its independent test run declare this effect. |
| `delegated` | Applies to the general Python process runner. The calling `Invoke` pins `delegatedSource` to the content IRI of the `run.py` to execute and declares the actual effect of that job. |

A process job normally inherits the component's `effect`. When the surrounding workflow performs additional operations, use `execution.effect` to specify the effect of the delegated work itself. For example, clarification in `engineering-study` requires an answer from the author. The comparison of alternatives delegated to the runner is `pure`. Ordinary nested calls take the effect of the called revision. Preparation and unpacking code only transform inputs.

### Define fixed cases and assertions

Each case in `cases.json` defines its primary input with `request` and optional `parameters`. Put the other port values in `inputs`, as in the [scientific instrument cases](../../authoring/integration/scientific-instrument/cases.json). `expected` fixes the independent reference and `basis` explains how it was obtained. The freeze manifest records the primary input and reference digests in `cases[].input` and `cases[].reference`. For additional inputs, `cases[].inputs` records a digest for each name. The execution receipt uses the same names in `inputs_sha256`. The batch goal requests only the primary result. Qualification cases also reference the exposed projections.

Set `preferGiven: true` on an input port to prefer a value explicitly supplied with the goal, such as a separate settlement tariff. An upstream default can supply the port when the goal omits the value.

The batch passes optional `assertions` unchanged to `draft-component`. The [budget check](../../authoring/earth/storage-cost-ceiling/spec.json) uses `arguments` to map the bill and budget to named ports, `relation` and `scope` to identify the question, and `output` and `pointer` to locate `{verdict, basis}`. The output can support a decision only if the checker for that invocation passes. A `fail` verdict can be a verified negative answer.

The [bounded linear proof component](../../authoring/earth/finite-linear-proof/) uses `"candidate": {"port":"candidate","pointer":"/point"}` for feasibility and optimality assertions. Adding a counterexample while keeping the model and candidate point unchanged can supply new evidence against the original proposition. The checker still receives the complete candidate. The cost and relaxation lower bound assertions also take the complete candidate as their argument.

## Compare candidates

```sh
py=../noema/.venv/bin/python
stage=$(mktemp -d)
"$py" -B tools/campaign/review.py "$stage/comparison.json"
```

You can append the path of a read-only format 2 reference library, such as `.`. For each declaration key, the report lists the draft digest, author decision, candidates and any omissions in `missing`.

`catalog.COHORTS` fixes the order in which work becomes visible. Stage 0 contains the 63 base components. The next stages introduce the linear stage and shared methods, the rotary stage and finally the flexible transmission. Drafts within a stage can see one another. Across stages, each draft can see only earlier contributions. Admission follows that order and respects dependencies within each stage.

If the review omits a candidate, the command writes the report and exits with an error. Check each candidate's interface, evidence and scope. Record each reviewed `{component, graph}` pair in `compared`. The `decision` must include `author`, `choice`, `reason`, `boundary` and `evidence_limits`.

For the current batch, review the 12 revisions at `6.0.1` against their `6.0.0` graphs in `kit-2`. The reference library for `review.py` is the `library/` directory inside that kit. Keep the other 56 revisions at `6.0.0`. Retain the explicit comparisons with the `5.0.0` graphs for all 63 original components, including those revised again. The [offline guide](../../docs/qualification/offline.md#compare-the-two-baselines) lists the revisions and the checks for each baseline.

## Admit revisions to a staging library

```sh
"$py" -B tools/campaign/qualify.py "$stage/project" "$stage/library" --publish --only-publish
```

Start with an empty library. To process only selected components and their transitive dependencies, append one or more declaration keys. The tool first compares the batch with the target library and checks the drafts against one another. It writes `project/review.json`. For each revision, `--publish` then performs three steps in order.

1. `publish(kind="knowledge", document=...)` registers the graph in the project without writing to the library.
2. `admit(graph=..., preview=true)` returns the actual candidates and the current `review` digest. The tool checks coverage against `compared`.
3. `admit(graph=..., review=..., decision=...)` admits the revision. `library.json` stores `admission` separately on the graph entry, leaving the registered graph unchanged. Receipts record the graph digest in `digest` and the admission record digest in `admission_digest`.

`project/freeze.json` pins the drafts and cases. `project/receipts/` holds the actual receipts. With `--only-publish`, the tool skips execution and the receipts report zero cases run.

If admission fails, inspect `project/errors/`. Registered revisions are immutable. After fixing the runtime environment, you can retry with the same batch contents. If you change registered content, assign new versions to the affected revisions and their downstream dependents, update the dependencies and use a new project directory.

## Recheck a batch

With the local interpreters and external tools in place, use a separate project to run the cases against the frozen digests. The example checks the two transport workflows and their dependencies. Omit the last two keys on the first line to check the entire batch.

```sh
"$py" -B tools/campaign/qualify.py "$stage/check" "$stage/library" --lock "$stage/project/freeze.json" car-cycle-energy railway-running-time
"$py" -B tools/campaign/reimport.py "$stage/imports" "$stage/check"
"$py" -B tools/campaign/handoff.py "$stage/handoff" "$stage/library"
"$py" -B -m unittest discover -s tools/campaign -v
```

The tool exports `check/evidence/` only after every execution and assessment in the run succeeds. `reimport.py` imports the evidence twice into a fresh project across two sessions. `handoff.py` separately checks the clarification request, the reply, replay of the reply and rejection of a conflicting reply. It requires the staging library to include the revision with the clarification case.

### Check compositions and standalone deliveries

Install the relevant domain runtimes and use a library containing all the components needed by each study.

```sh
"$py" -B tools/campaign/natural_studies.py "$stage/studies" "$stage/library"
"$py" -B tools/campaign/water_study.py "$stage/water" "$stage/library"
"$py" -B tools/campaign/price_answers.py "$stage/water" "$stage/library"
"$py" -B tools/campaign/factory_study.py "$stage/factory" "$stage/library"
"$py" -B tools/accept_products.py "$stage/products" --library "$stage/library"
```

The storage and instrument studies submit 11 questions through `advance`, the water studies submit 12 and the factory studies submit 2. Each series starts in an empty project. Give each question a stable `request` identifier. For the first question, supply known values in `given` and request the final deliverable with `want` or ask for a verdict with `decide`. When adopting specialist methods, supply `adopt` and an `adoption_basis` for each method. For follow-ups, reference the preceding receipt with `base` and list only changed inputs in `change`. Supply `decide` when the criterion changes. The core determines which calls to make and which results it can reuse.

After the water study, `price_answers.py` uses the same project to submit three independent replies to the threshold question from `mixed`. The author confirms that the price meets the threshold, the AI gives a conditional affirmative answer, and the author reports a price below the threshold in a separate branch. Set `observations[].question` to the `questions[].id` from the original receipt. Use the same verification rules for the original execution and the replies. Each branch retains its own evidence alongside the evidence for the original question.

Each question under `natural/`, `water/` and `factory/` retains `request.json`, `advance.json` and the raw `records.json` returned by `inspect(receipt=..., view="records")`. The extracted draft, proposal, plan and execution, together with the separately retrieved `plan-graph.json`, support individual checks. The `stageInput` bindings of the executed plan identify the entries in `reused`. The offline bundle in `evidence/` is rooted at the question's receipt. `export.json` records the scope of the export.

Each of the four `cold-*` comparisons recomputes the result from scratch in its own project and store. The checks cover both trajectories, tariffs, charges for each interval, totals and the budget decision where applicable.

`advance` returns ordered arrays of IRIs in `proposals`, `plans` and `executions`. The `records` view of `inspect` retains the `request`, initial `draft` and individual `rounds`. The scripts verify that each of the original 25 questions finishes in one round. The summaries extract the individual `proposal`, `plan` and `execution` references from `rounds[0]`. For questions spanning multiple rounds, check the actual links within each round.

`accept_products.py` separately checks the pinned implementation for delivery and the two control policies. It checks both closed-loop plans under the same initial conditions before running each one. After the MCP service exits, it verifies the offline program and both complete feedback trajectories again.
