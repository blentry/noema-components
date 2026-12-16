# Structural, fluid, thermal, and multiphysics analysis of equipment

## Intended Result

For equipment subject to structural, fluid, thermal, or coupled effects, connect the goal, models, implementation, verification, and feedback in one executable process with explicit boundaries and supporting evidence.

## The practical problem

Design decisions about mechanical parts, heat exchangers, pumps, ducts, and devices with fluid-structure interaction must account for geometry, physical assumptions, and numerical error.

## Inputs

- The goal, its boundaries, and what is already known about the conditions for acceptance.
- Available models, data, materials, constraints, and tooling environment.
- Versions, assumptions, and external decisions that the project must preserve.

## Deliverables

- An explicit process definition for the chosen question.
- A record of the inputs, outputs, preconditions, checks, and status of each stage.
- Models, data, designs, reports, or evidence packages for the next stage.

## Scope

This process applies to equipment whose analysis requires geometry, boundary conditions, material properties, and coupling between physical fields.

## Development workflow

```mermaid
flowchart LR
    A["Target operating conditions"] --> B["Geometry and materials"] --> C["Governing equations"] --> D["Mesh and time step"] --> E["Field solution"] --> F["Convergence and sensitivity"] --> G["Design window"] --> H["Delivery"]
```

Target operating conditions → Geometry and materials → Governing equations → Mesh and time step → Field solution → Convergence and sensitivity → Design window → Delivery

## Related Method Designs

`method-06-parametric-geometry`, `method-14-field-simulation`, `method-15-mesh-and-time-step-study`, `method-16-uncertainty-propagation`, `method-18-independent-reference-comparison`, `method-17-process-window`, and `method-24-evidence-package`

These design references suggest deliverables that a process author can connect. An executable component declares the selected calls and bindings. The complete component can also be called from another explicit process.

## Implementation Choices

FreeCAD, Gmsh, OpenFOAM, NGSolve, Nutils, and ParaView.

The author selects a backend and declares its inputs, outputs, effects and checks. An offered replacement is evaluated against the same semantic and verification responsibilities.

## Public methods, frameworks, and case studies

FreeCAD, Gmsh, OpenFOAM, NGSolve, Nutils, and OpenMDAO.

Public sources explain the rationale for the process and its boundaries. The project still needs evidence specific to the current goal.

## Composition in Noema

The author selects a root component and declares the methods, input bindings and evidence required at each stage. A `call` can enter a nested process. The run records the actual steps, and each claim retains its scope.

## Automated checks

- Do input and output concepts, ports, units, and versions match, and do all dependencies resolve?
- Are recursive calls bounded, and are all required inputs and preconditions accounted for?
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

## Evidence and Progress

Claims report `pass`, `fail`, `conditional`, `unknown` or `conflict` within their declared scope. Missing evidence leaves a claim unknown. Outstanding assumptions keep its conclusion conditional. Applicable opposing evidence remains visible as a conflict.

The process status `waiting` identifies a pending typed question or observation. A completed process can contain any claim verdict. The fixed case states what evidence and outcome it expects.

## Reuse across domains

Other processes can share `method-06-parametric-geometry`, `method-14-field-simulation`, `method-15-mesh-and-time-step-study`, `method-16-uncertainty-propagation`, `method-18-independent-reference-comparison`, `method-17-process-window`, and `method-24-evidence-package`. An implementation from a related domain can also take the place of an individual stage. This process is particularly useful for equipment whose analysis requires geometry, boundary conditions, material properties, and coupling between physical fields.

## Open implementation questions

- How should the deliverables on this process card map to stable concepts and ports?
- How should the process describe interchangeable implementations and evidence requirements at the boundaries between stages?
- Which bounds or counterexamples would establish optimality for the selected objective?
- How can a single large implementation produce multiple claims that can each be verified independently?
