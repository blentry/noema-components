# Environment, agriculture, resources, and geospatial information

## What this route promises

For environmental, agricultural, resource, and geospatial studies, connect the goal, models, implementation, verification, and feedback in one executable route with explicit boundaries and supporting evidence.

## The practical problem

Water resource management, agriculture, ecological monitoring, and mineral resource planning all require teams to consider spatial data, sampling bias, uncertainty, and the scope of the decision together.

## Inputs

- The goal, its boundaries, and what is already known about the conditions for acceptance.
- Available models, data, materials, constraints, and tooling environment.
- Versions, assumptions, and external decisions that the project must preserve.

## Deliverables

- A traceable route map tailored to the goal.
- A record of the inputs, outputs, preconditions, checks, and status of each stage.
- Models, data, designs, reports, or evidence packages for the next stage.

## Scope

This route applies to environmental or resource systems that depend on location, observations, resources, and interventions.

## Development workflow

```mermaid
flowchart LR
    A["Question and spatial extent"] --> B["Data and observations"] --> C["Spatial and temporal sampling"] --> D["Model fitting"] --> E["Uncertainty"] --> F["Comparison of interventions or alternatives"] --> G["Evidence for decisions"]
```

Question and spatial extent → Data and observations → Spatial and temporal sampling → Model fitting → Uncertainty → Comparison of interventions or alternatives → Evidence for decisions

## Direct component references

spatial-analysis, `fragment-11-sampling-design`, `fragment-10-experiment-design`, `fragment-12-parameter-identification`, `fragment-16-uncertainty-propagation`, `fragment-17-process-window`, and `fragment-24-evidence-package`

These dependencies show how deliverables relate to each other. They impose no fixed hierarchy of component types. Another route can use this entire route as a verifiable deliverable.

## Alternative implementations and open-source backends

QGIS, GDAL, PDAL, R, SciPy, and xarray.

Backends implement steps or process materials. To keep them interchangeable, the route must preserve the meaning of its inputs, outputs, evidence, and failures across implementations.

## Public methods, frameworks, and case studies

QGIS, GDAL, PDAL, SciPy, R, and methods for remote sensing and spatial analysis.

Public sources explain the rationale for the process and its boundaries. The project still needs evidence specific to the current goal.

## Composition in Noema

The route starts from a single goal. Each stage declares its required inputs, deliverables, evidence requirements, and implementation options. At run time, Noema uses the goal and the selected knowledge graphs to determine a concrete path. A stage can recursively call another route or a work fragment. Each run produces its own record, and its evidence applies only within the scope declared for that run.

## Automated checks

- Do input and output concepts, ports, units, and versions match, and do all dependencies resolve?
- Does the path contain cycles, missing stages, or unmet preconditions?
- Do the models, data, code, and tool artifacts have digests and pinned sources?
- Do calculations, rule checks, simulations, and independent comparisons pass on replay?
- Are the run logs, generated artifacts, and records of evidence scope complete?

## Questions requiring external evidence or expert judgment

- Does the goal reflect the problem the user needs to solve?
- Are the model assumptions appropriate for the real system and the level of risk?
- Do the results justify a design, release, or safety decision?
- What real-world effects and organizational responsibilities fall outside the stated scope?

## Example

An environmental, agricultural, resource, or geospatial project has a clear goal and the materials needed to proceed. The team produces intermediate deliverables in sequence and pauses at key stages to check preconditions and evidence.

## Counterexample

A project has only a vague name, omits the scope of its goal, lacks observable inputs, or calls for every real-world conclusion in a single step.

## Failure, uncertainty, and waiting states

- `rejected` means the inputs or interfaces fail to meet requirements, or a hard constraint is violated.
- `unknown` means the evidence has insufficient scope, the model cannot be fully specified, or the search found no path it could justify.
- `waiting` means the route needs input from an author or domain expert, an external decision, or an on-site observation.
- `pass` means the current run is complete and the evidence supports its results within the stated scope.

## Reuse across domains

Other routes can share spatial-analysis, `fragment-11-sampling-design`, `fragment-10-experiment-design`, `fragment-12-parameter-identification`, `fragment-16-uncertainty-propagation`, `fragment-17-process-window`, and `fragment-24-evidence-package`. An implementation from a related domain can also take the place of an individual stage. This route is particularly useful for environmental or resource systems that depend on location, observations, resources, and interventions.

## Open implementation questions

- How should the deliverables on this route card map to stable concepts and ports?
- How should the route describe interchangeable implementations and evidence requirements at the boundaries between stages?
- In a large search space, how can the search preserve uncertainty about optimality when it has found only a provisional path?
- How can a single large implementation produce multiple claims that can each be verified independently?
