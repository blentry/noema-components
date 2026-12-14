# Implementing an engineering system

## What this route promises

For engineering systems in general, connect the goal, models, implementation, verification, and feedback in one executable route with explicit boundaries and supporting evidence.

## The practical problem

Engineers need to turn a loosely defined goal into a system they can verify, keeping a record of each trade-off and its supporting evidence.

## Inputs

- The goal, its boundaries, and what is already known about the conditions for acceptance.
- Available models, data, materials, constraints, and tooling environment.
- Versions, assumptions, and external decisions that the project must preserve.

## Deliverables

- A traceable route map tailored to the goal.
- A record of the inputs, outputs, preconditions, checks, and status of each stage.
- Models, data, designs, reports, or evidence packages for the next stage.

## Scope

This route applies to any engineering system with clearly defined goals, boundaries, interfaces, models, or deliverables.

## Development workflow

```mermaid
flowchart LR
    A["Goal and boundaries"] --> B["Requirements and constraints"] --> C["System decomposition"] --> D["Architecture and interfaces"] --> E["Comparison of alternatives"] --> F["Build or simulation"] --> G["Integration and verification"] --> H["Release and operational feedback"]
```

Goal and boundaries → Requirements and constraints → System decomposition → Architecture and interfaces → Comparison of alternatives → Build or simulation → Integration and verification → Release and operational feedback

## Direct component references

`fragment-03-requirements-architecture-allocation`, `fragment-04-design-trade-study`, `fragment-05-interface-closure`, `fragment-18-independent-reference-comparison`, and `fragment-24-evidence-package`

These dependencies show how deliverables relate to each other. They impose no fixed hierarchy of component types. Another route can use this entire route as a verifiable deliverable.

## Alternative implementations and open-source backends

SysML v2, Capella/OpenMBEE, StrictDoc, and Doorstop.

Backends implement steps or process materials. To keep them interchangeable, the route must preserve the meaning of its inputs, outputs, evidence, and failures across implementations.

## Public methods, frameworks, and case studies

The NASA Systems Engineering Handbook, Arcadia/Capella, SysML v2, and lifecycle process standards.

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

A systems engineering project has a clear goal and the materials needed to proceed. The team produces intermediate deliverables in sequence and pauses at key stages to check preconditions and evidence.

## Counterexample

A project has only a vague name, omits the scope of its goal, lacks observable inputs, or calls for every real-world conclusion in a single step.

## Failure, uncertainty, and waiting states

- `rejected` means the inputs or interfaces fail to meet requirements, or a hard constraint is violated.
- `unknown` means the evidence has insufficient scope, the model cannot be fully specified, or the search found no path it could justify.
- `waiting` means the route needs input from an author or domain expert, an external decision, or an on-site observation.
- `pass` means the current run is complete and the evidence supports its results within the stated scope.

## Reuse across domains

Other routes can share `fragment-03-requirements-architecture-allocation`, `fragment-04-design-trade-study`, `fragment-05-interface-closure`, `fragment-18-independent-reference-comparison`, and `fragment-24-evidence-package`. An implementation from a related domain can also take the place of an individual stage. This route is particularly useful for any engineering system with clearly defined goals, boundaries, interfaces, models, or deliverables.

## Open implementation questions

- How should the deliverables on this route card map to stable concepts and ports?
- How should the route describe interchangeable implementations and evidence requirements at the boundaries between stages?
- In a large search space, how can the search preserve uncertainty about optimality when it has found only a provisional path?
- How can a single large implementation produce multiple claims that can each be verified independently?
