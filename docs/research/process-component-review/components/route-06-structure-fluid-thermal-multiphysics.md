# Structural, fluid, thermal, and multiphysics analysis of equipment

## What this route promises

For equipment subject to structural, fluid, thermal, or coupled effects, connect the goal, models, implementation, verification, and feedback in one executable route with explicit boundaries and supporting evidence.

## The practical problem

Design decisions about mechanical parts, heat exchangers, pumps, ducts, and devices with fluid-structure interaction must account for geometry, physical assumptions, and numerical error.

## Inputs

- The goal, its boundaries, and what is already known about the conditions for acceptance.
- Available models, data, materials, constraints, and tooling environment.
- Versions, assumptions, and external decisions that the project must preserve.

## Deliverables

- A traceable route map tailored to the goal.
- A record of the inputs, outputs, preconditions, checks, and status of each stage.
- Models, data, designs, reports, or evidence packages for the next stage.

## Scope

This route applies to equipment whose analysis requires geometry, boundary conditions, material properties, and coupling between physical fields.

## Development workflow

```mermaid
flowchart LR
    A["Target operating conditions"] --> B["Geometry and materials"] --> C["Governing equations"] --> D["Mesh and time step"] --> E["Field solution"] --> F["Convergence and sensitivity"] --> G["Design window"] --> H["Delivery"]
```

Target operating conditions → Geometry and materials → Governing equations → Mesh and time step → Field solution → Convergence and sensitivity → Design window → Delivery

## Direct component references

`fragment-06-parametric-geometry`, `fragment-14-field-simulation`, `fragment-15-mesh-and-time-step-study`, `fragment-16-uncertainty-propagation`, `fragment-18-independent-reference-comparison`, `fragment-17-process-window`, and `fragment-24-evidence-package`

These dependencies show how deliverables relate to each other. They impose no fixed hierarchy of component types. Another route can use this entire route as a verifiable deliverable.

## Alternative implementations and open-source backends

FreeCAD, Gmsh, OpenFOAM, NGSolve, Nutils, and ParaView.

Backends implement steps or process materials. To keep them interchangeable, the route must preserve the meaning of its inputs, outputs, evidence, and failures across implementations.

## Public methods, frameworks, and case studies

FreeCAD, Gmsh, OpenFOAM, NGSolve, Nutils, and OpenMDAO.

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

A project involving the analysis of coupled physical fields in equipment has a clear goal and the materials needed to proceed. The team produces intermediate deliverables in sequence and pauses at key stages to check preconditions and evidence.

## Counterexample

A project has only a vague name, omits the scope of its goal, lacks observable inputs, or calls for every real-world conclusion in a single step.

## Failure, uncertainty, and waiting states

- `rejected` means the inputs or interfaces fail to meet requirements, or a hard constraint is violated.
- `unknown` means the evidence has insufficient scope, the model cannot be fully specified, or the search found no path it could justify.
- `waiting` means the route needs input from an author or domain expert, an external decision, or an on-site observation.
- `pass` means the current run is complete and the evidence supports its results within the stated scope.

## Reuse across domains

Other routes can share `fragment-06-parametric-geometry`, `fragment-14-field-simulation`, `fragment-15-mesh-and-time-step-study`, `fragment-16-uncertainty-propagation`, `fragment-18-independent-reference-comparison`, `fragment-17-process-window`, and `fragment-24-evidence-package`. An implementation from a related domain can also take the place of an individual stage. This route is particularly useful for equipment whose analysis requires geometry, boundary conditions, material properties, and coupling between physical fields.

## Open implementation questions

- How should the deliverables on this route card map to stable concepts and ports?
- How should the route describe interchangeable implementations and evidence requirements at the boundaries between stages?
- In a large search space, how can the search preserve uncertainty about optimality when it has found only a provisional path?
- How can a single large implementation produce multiple claims that can each be verified independently?
