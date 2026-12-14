# Offline rebuild and qualification audit

## Replay a sealed kit

Unpack the kit on a regular Linux filesystem on Ubuntu 24.04 x86_64. The host needs the system Python 3.12, GNU tar, gzip, `unshare`, `bwrap` and support for unprivileged user namespaces. Run the commands below from the kit root, which contains `inventory.json`. Use a fresh output directory outside the kit.

The default is two concurrent jobs. During an earlier run with four jobs, a Python subprocess exited unexpectedly in the heat column case. The cause remains unknown.

```bash
unshare -Urn /bin/true
bwrap --unshare-all --ro-bind / / /bin/true
/usr/bin/python3 -I replay.py . ../reproduction --jobs 2
```

To run the stages separately, invoke the replay command three times, appending `--step build`, `--step cases` and `--step audit` in that order. Use the same kit and output directory for all three. If a stage fails, keep the directory and the logs for each group. Choose a fresh directory for a full retry. Acceptance requires a successful audit after the build and case runs.

### Verify a completed replay

Run this read-only check from the kit root after a full replay. It checks the runtime, group membership, exported graphs and materials, repeat imports, composition studies, handoff, delivered products and test logs against `audit.json`. It neither reruns cases nor imports projects.

```bash
/usr/bin/python3 -I replay.py . ../reproduction --step verify
```

On every invocation, the replay tool checks the complete file set and recomputes the SHA-256 digest of every file listed in `inventory.json`. It installs the native layer under `unshare -Urn` and runs the remaining workloads under `bwrap --unshare-all`. Only the loopback interface is available. The kit mounts read-only at `/kit` and the output directory mounts at `/runtime`.

The build uses `core/` and the pinned tools to rebuild the core wheel. The audit checks the build inputs, installation records for each Python environment and the core files actually installed. It verifies each module against the ontology lock and recomputes the verification rules digest in the order specified by `_RULE_FILES` in `assessment.py`. OpenROAD, KLayout, SKY130hd and MODFLOW use separately pinned materials.

## Check the evidence for completeness

The entries in `library/library.json` (format 2), `freeze.json` and `library/authoring/*/*/spec.json` must correspond one to one. Each revision has the form `component:version`. `publish` registers a graph in a project. The graph itself contains no admission decision. `admit` writes the actual candidates, review digest, five-field author decision and admission digest to `admission` in the library index. The audit recomputes both digests, checks the decision and verifies that `compared` covers all actual candidates. It checks each exported knowledge graph against its declared purpose, digest and specification. Registration in a project alone cannot establish admission to the library.

Use each declaration's `key`, `group` and `dependencies` to determine the components and transitive dependencies that each group must run. Check the revision targeted by every `usesGraph`. Upstream components that supply only materials also require qualification in the group. Multiple uses of the same revision within one group require one set of fixed cases. Each group that uses the revision must produce its own evidence.

### Fixed cases and tests

Under `results/<group>/`, `freeze.json` records the fixed conditions, `receipts/` holds one receipt per case, `materials/` contains the pinned inputs and references, and `artifacts/` contains the deliverables. `export.json` summarizes the export and `evidence/` holds the evidence bundle. `case_source` pins the digest of the raw `cases.json` file in the component directory. Check each request, independent reference, source, tolerance, verification step and judgment. A case can pass qualification by reproducing an expected rejection or an unknown result. See `library/docs/qualification/basis.md` in the kit for the limits of each claim.

`inputs` and `outputs` are arrays of named ports. Within each component's material directory, `<case>-input.json` holds the primary request and `<case>-input/<port>.json` holds each additional input. Match `input` and `inputs` in the freeze manifest to `request_sha256` and `inputs_sha256` in the receipt. `projectFrom` and `pointer` locate the value to project from the primary output.

For both the ordinary run and the qualification plan, the audit checks projections, actual values, every port passed to the checker, and the execution and verification rules digests. `claim_results` links each claim to a specific invocation, check event, artifact and source. The component check and the qualification recheck count as two checks of one case.

The component test logs in `regressions/` must account for every test file under `authoring/`. `methods.log` records the tests in the kit's `verification/tests/` against the installed core. They cover first use, component extraction with selected inputs or methods left open, finite scenarios, solving, adoption and withdrawal of verification methods, measurement limits, qualification scope, evidence independence, proofs of propositions, execution history and delegation. Count the two test suites separately. A skipped test or missing group fails the audit.

`handoff/handoff.json` records the 19-step handoff using the fixed reply in the declaration. The checks cover waiting for input, a wrong request identifier, a restart, the reply, replay of the same reply and rejection of a conflicting reply. Evidence from live sessions stays in the separate research package.

### Composition studies

`advance` handles the original 25 questions and five motion control questions. The initial request supplies actual facts and requirements. Follow-ups use `base` and `change` and include the question and grounds for adopting a method where needed. These requests must omit call lists and explicit references to historical deliveries. A separate finite comparison of heat pump policies runs four rounds on two specified trajectories. Together these studies produce 31 receipts covering 34 rounds and 68 semantic checks.

- `studies/natural.json` records 11 questions on composition and changes to a problem. The storage study calculates the initial bill, changes the settlement tariff, changes the dispatch tariff, changes the load and checks whether the bill exceeds the budget. The respective call counts are 3, 1, 2, 3 and 1. Each of the four follow-ups has a full recomputation without history for comparison. Check the billing request, both input trajectories, the results and their digests. The instrument study first calls calibration and playback. It then reuses the model for a different time window and calls only playback. Values outside the model's scope should yield `unknown`.
- `water/water.json` covers 12 water allocation and linear proof questions with 46 decisions. Price changes reuse the exchange certificate from the first question. A receipt for a completed first-day purchase changes the feasible set and requires a new certificate. In `mixed`, a counterexample disproves optimality over the entire interval, while optimality at the actual price remains unknown. In `unproved`, the evidence establishes a feasible point and cost but supplies no lower bound. Both have `accepted` set to `null`. Neither establishes optimality. In `p2`, the price is known and the counterexample settles the question.
- `factory/factory.json` covers the three-hour and four-hour cases. Each calls the whole-batch model, general solver and general proof component in sequence. Check the actual whole-batch quantities, cost, lower bound and proof. The propositions refer to different models, so a verdict for one cannot settle the other.
- `water/answers.json` records three independent replies to the same price question. An author confirms that the price meets the threshold, an AI gives a conditional answer, and an author confirms a price below the threshold. The respective verdicts are `pass`, `conditional` and `fail`. Check the original proposition, conditions, respondent, evidence bundle and unchanged counterexample to the universal claim.
- `comparison/preparations/` pins the IFC file accessed under controlled reads, along with the plans, runs and separate qualifications for both policies. `comparison/comparison/policies/` records four pure computations on the same verified trajectories. The limits are 38.5 kWh of electricity and 18 K⋅h of discomfort during occupied hours. Only the threshold policy passes under normal feedback. Only the proportional policy passes with a clock fault. Neither policy works as a fixed choice for both scenarios. Choosing a policy by scenario requires observing the scenario before making the choice.

For each question, compare `request.json`, `advance.json`, the `records.json` returned by `inspect` and the receipt's evidence bundle in `evidence/`. Match the ordered `proposals`, `plans` and `executions` arrays to each round's draft, proposal, plan and execution in `rounds` and to `plan-graph.json`. Both the proposal and the plan must have a semantic check of `consistent`. Verify reuse against the actual `stageInput` bindings, inheritance records from the execution, original calls, returned materials and check events.

In `decisions`, a proposition's identity depends on the relation, scope, contracts and digests of the values selected by the arguments. `argument_pointers` can select just the point within a candidate. `materials` must still pin the entire input, including the certificate. Each check must link to the corresponding deliverable.

Each `effect` must match its declaration in the graph. For delegated calls, also check `delegatedSource` against the runtime `entry_source`. An external execution records its intent before its result, so checkpoint numbers can exceed the logical step count. Check each attempt, receipt and actual output. Every composition study must have zero external actions.

### Motion control and standalone products

`motion/motion.json` covers A, B, C and two counterexamples on C. Each `product/` directory contains a controller, environment description, model, trajectories and an independent verification program. After stopping the service, replay a copy with `python3 -I -S -B verify.py`. For C, append `incumbent` to rerun the specified existing program or `rigid` to rerun the actual program from B. Check the source, control law, trajectories, overshoot, settling time, steady-state error and command limits.

`motion/bench/manifest.json` pins the delivered `motion-verify` graph, program entry point, environment, usage instructions, license and materials. In the mechanics environment, `bench(request)` prepares the replay of the actual `init/step` programs. `motion/programs.json` records the full reports and the model and program digests. Five groups of three scenarios give 15 scenarios in all.

The program checker `verify_program` and the outer checker `check` for matrix control laws share an RK4 reference independent of the matrix exponential calculation. Compare the command and load position at each sample, every metric and each pass or fail verdict. Use an absolute tolerance of `2e-9` and a relative tolerance of `2e-8`. When the response never settles within the band, the `null` values must match. The [read-only verification step](#verify-a-completed-replay) does not rerun the programs.

`detached/acceptance.json` checks `wheel.pyz` built from the constant-mass model, both feedback policies and their delivery manifests. After the MCP service stops, verify the inverse calculation, rejection of variable mass and both feedback trajectories. Delivery alone cannot establish that the recipient used the materials.

`products/` reconstructs the PCB fabrication package, chip layout, geospatial data, survey database, wheel versions and `.pyz` files by case. Check the contents of each named product and `sha256.json`. `import.json` records the import of each evidence bundle into an empty project, a second import after restart and the checks for each case.

### Final audit

Once all groups finish their fixed cases, the specialist studies, underlying evidence audit and repeat imports can read the group results concurrently. They share the concurrency limit set by `--jobs`. Import each group into its own empty project and import it again after a restart. Both graph and material counts must match the export for each group.

The full replay writes `audit.json` only when all checks pass. `revisions` and `unique_cases` count distinct entries across the library. `receipts` includes repeated qualifications across groups. Matching totals cannot compensate for a missing group, missing material or incorrect case. Any failed check prevents a full acceptance result.

## Prepare a kit as a maintainer

Work from the root of the component repository. First use MCP to register, review and admit the target revisions. Confirm the batch's `freeze.json`. The commands below assume that the directory contains the library, declarations and freeze manifest. The first lists the expected schedule. The second audits one existing project that covers the full library.

```bash
/usr/bin/python3 -I tools/verify_publication.py . --schedule
../noema/.venv/bin/python -I tools/verify_publication.py --core ../noema . /path/to/project
```

For a grouped audit, replace the project argument with all the project directories, each named after its group. The full audit uses the `pyoxigraph` version pinned in the core environment to recompute graph digests. It reads the ontology lock and verification rule sources without importing component code. For a sealed kit, replace `.` with `$KIT/library` and the directory following `--core` with `$KIT/core`.

### Prepare the four layers from source

The authoring host needs `python3-apt`, the native toolchain, `uv`, `python3-packaging`, GCC, Python headers and `curl`. Prepare both EnergyPlus versions and the building wheels according to `authoring/building/offline/SHA256SUMS`. Place FreeRouting in `authoring/electronics/offline` and check it against the digest pinned in the native script. Initial preparation of the Python, ASIC and MODFLOW layers downloads any releases missing from the cache. Keep download caches outside the kit. The Python layer can reuse wheels from the same preparation directory.

```bash
PREVIOUS="$HOME/noema-solve-qualification/verification/offline/kit-2"
KIT="$HOME/noema-solve-qualification/revision/kit"
/usr/bin/python3 -I tools/offline_native.py prepare "$KIT"
/usr/bin/python3 -I tools/offline_python.py prepare "$KIT" --core-source ../noema
/usr/bin/python3 -I tools/offline_asic.py prepare "$KIT" --cache "$HOME/.cache/noema/asic"
/usr/bin/python3 -I tools/offline_mf6.py prepare "$KIT"
../noema/.venv/bin/python -B tools/seal.py "$KIT" ../noema docs/qualification/freeze.json --baseline "$PREVIOUS"
```

### Reuse cached layers with a staging library

Use this alternative when the previous kit targets the same platform and the new library is in a separate staging directory. First complete `--publish --only-publish` in a fresh directory. `--staging` reads `library.json` and `components/` from the specified library. The sealing tool reads `review.json` and `receipts/` alongside this batch's `freeze.json`. It checks the author decisions, candidate coverage, graph and admission digests, and every dependency file.

The publication project retains the review records. The kit root and its bundled library each receive a copy of the current freeze manifest. Sources, declarations and tools still come from the current checkout. The previous kit, the library in the working tree and its freeze manifest remain unchanged.

```bash
ROOT="$HOME/noema-solve-qualification/revision"
KIT="$ROOT/kit"
PREVIOUS="$HOME/noema-solve-qualification/verification/offline/kit-2"
mkdir "$KIT"
cp -a --reflink=never "$PREVIOUS"/{native,python,asic,mf6} "$KIT/"
../noema/.venv/bin/python -B tools/seal.py "$KIT" ../noema "$ROOT/publication/project/freeze.json" --staging "$ROOT/publication/library" --baseline "$PREVIOUS"
/usr/bin/python3 -I "$KIT/replay.py" "$KIT" "$ROOT/reproduction" --jobs 2
```

Before sealing, the kit directory must contain only `native/`, `python/`, `asic/` and `mf6/`. If core source files or the ontology have changed, prepare the Python layer again before running `seal.py`. Sealing verifies each layer's manifest, scripts and digests and checks the core build inputs. It rebuilds drafts in a temporary directory from the local declarations and compares each frozen `draft`, registered graph's RDF digest, separate admission record and set of materials. Sealing neither publishes components nor runs cases.

## Compare the two baselines

This batch uses core `0.6.0` with core semantics and shapes at `7.0.0`. The same replay entry point checks two distinct comparisons. The `previous` and `baseline` sections of `audit.json` identify which release each comparison covers.

### Previous sealed kit

Pass the original sealed `kit-2` directory to `--baseline`. Sealing copies its `inventory.json`, `freeze.json` and `library/library.json` into `verification/previous/` as `inventory.json`, `freeze.json` and `library.json`. The new kit can then replay independently.

All 68 revisions in `kit-2` were at `6.0.0`. The current batch moves exactly the 12 components below to `6.0.1`. For each of these components, the declaration must set `decision.choice` to `revise` and include its `6.0.0` graph in `compared`. The replay checks that the graph IRI and draft digest have changed while `case_source` and `cases` remain identical.

| Reason for revision | Component keys |
|---|---|
| Program interface for sampled controllers | `motion-verify` |
| Translation of each component's pinned `resources/README.md` | `aqueous-mix-fill`, `dissolution-f2`, `fhir-r4-sampleddata-reader`, `food-nutrition-balance`, `mit-bih-ecg-playback`, `mit-bih-ecg-signal-chain`, `paqmon-holdout-calibration`, `paqmon-sensor-calibration` |
| Translation of the pinned `resources/ASSET-LICENSES.md` | `energyplus-5zone-annual` |
| Translation of the pinned `CR-001.md` | `dual-pump-pmod-stimulus` |
| Updated dependency on the revised ECG signal chain | `medical-device` |

The ECG signal chain pins the revised playback graph, and `medical-device` pins the revised signal chain. The remaining 56 revisions stay at `6.0.0`. Compare their complete freeze records and library entries, including graph, admission and material digests. All other published materials must remain unchanged. Check all 136 fixed cases against their original IDs, inputs, references, rationale and tolerances. Run and assess them again in fresh projects. `audit.json` records this comparison in `previous`.

### Earlier qualification baseline

The kit also retains `verification/prior.json` from `kit-2`. This file identifies the earlier `5.0.0` batch of 63 components and 129 cases. Check the `revise` decisions and the explicit comparisons with the corresponding earlier graphs. For each review, check which revisions were visible at the time. The base library came first, followed by the linear stage, rotary stage and flexible transmission. A port `schema` may be inline or pinned by a complete material IRI. For a pinned reference, check the original bytes, the component's `usesSource` and the expanded schema on the port.

`baseline.changed` lists three differences from `5.0.0`. The reference for the water allocation case `quantifier-split` gained `threshold = 3`. The other two changes are in `boptest-building-energy-closed-loop`. They affect only the implementation IRI in `inputs.policy`, the policy source digest and `expected.policy_digest`. Each policy's `run.py` contains its own versioned delivery IRI, so a version change alters the source bytes. Both cases retain the original FMU, clock fault inputs, energy use, comfort measures, rejection counts and tolerances. The other 126 cases are unchanged.

| Case | Policy | Source SHA-256 prefix change |
|---|---|---|
| `same-day-ifc-baseline-feedback-clock-fault` | `heat-pump-control-policy` | `494ce494` to `d9fdb423` |
| `same-day-threshold-feedback-clock-fault` | `heat-pump-threshold-policy` | `97eba47d` to `9d52bbed` |

## Sources and licenses

Each layer's `manifest.json` lists distribution sources and digests. The native and Python layers also include `SHA256SUMS`. After rebuilding, see `native/usr/share/noema/native.json` for native tools and system packages, and each `*.dist-info` directory for Python licenses. Consult each component's `spec.json`, `resources/`, `LICENSE*` and documentation for models, references and licenses. Some upstream materials have only a source record. The kit is intended for personal reproduction on a local machine.
