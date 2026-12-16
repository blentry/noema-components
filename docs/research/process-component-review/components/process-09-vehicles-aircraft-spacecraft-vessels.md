# Road vehicles, railways, civil aviation, spacecraft, and vessels

## Intended Result

For road, rail, civil aviation, space, and marine systems, connect the goal, models, implementation, verification, and feedback in one executable process with explicit boundaries and supporting evidence.

## The practical problem

Transport and space systems share a common way of describing missions, environments, states, energy, and qualification. Engineers can substitute the physical model appropriate to each system.

## Inputs

- The goal, its boundaries, and what is already known about the conditions for acceptance.
- Available models, data, materials, constraints, and tooling environment.
- Versions, assumptions, and external decisions that the project must preserve.

## Deliverables

- An explicit process definition for the chosen question.
- A record of the inputs, outputs, preconditions, checks, and status of each stage.
- Models, data, designs, reports, or evidence packages for the next stage.

## Scope

This process applies to mobile systems subject to mission, environmental, dynamic, energy, and safety constraints.

## Development workflow

```mermaid
flowchart LR
    A["Mission and environment"] --> B["System decomposition"] --> C["Mass, energy, and interfaces"] --> D["Dynamics and control"] --> E["Scenario simulation"] --> F["Faults and operating limits"] --> G["Qualification"] --> H["Operational feedback"]
```

Mission and environment → System decomposition → Mass, energy, and interfaces → Dynamics and control → Scenario simulation → Faults and operating limits → Qualification → Operational feedback

## Related Method Designs

`method-02-system-boundary`, scenario-and-mission, `method-08-state-behavior`, `method-13-dynamic-simulation`, `method-16-uncertainty-propagation`, `method-07-hazard-risk-analysis`, qualification-scope, and `method-24-evidence-package`

These design references suggest deliverables that a process author can connect. An executable component declares the selected calls and bindings. The complete component can also be called from another explicit process.

## Implementation Choices

OpenModelica, FMI/FMPy, OpenMDAO, QGIS, and Python numerical tools.

The author selects a backend and declares its inputs, outputs, effects and checks. An offered replacement is evaluated against the same semantic and verification responsibilities.

## Public methods, frameworks, and case studies

The NASA Systems Engineering Handbook, Arcadia, SysML v2, FMI, and OpenMDAO.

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

A project involving road vehicles, railways, civil aviation, spacecraft, or vessels has a clear goal and the materials needed to proceed. The team produces intermediate deliverables in sequence and pauses at key stages to check preconditions and evidence.

## Counterexample

A project has only a vague name, omits the scope of its goal, lacks observable inputs, or calls for every real-world conclusion in a single step.

## Evidence and Progress

Claims report `pass`, `fail`, `conditional`, `unknown` or `conflict` within their declared scope. Missing evidence leaves a claim unknown. Outstanding assumptions keep its conclusion conditional. Applicable opposing evidence remains visible as a conflict.

The process status `waiting` identifies a pending typed question or observation. A completed process can contain any claim verdict. The fixed case states what evidence and outcome it expects.

## Reuse across domains

Other processes can share `method-02-system-boundary`, scenario-and-mission, `method-08-state-behavior`, `method-13-dynamic-simulation`, `method-16-uncertainty-propagation`, `method-07-hazard-risk-analysis`, qualification-scope, and `method-24-evidence-package`. An implementation from a related domain can also take the place of an individual stage. This process is particularly useful for mobile systems subject to mission, environmental, dynamic, energy, and safety constraints.

## Open implementation questions

- How should the deliverables on this process card map to stable concepts and ports?
- How should the process describe interchangeable implementations and evidence requirements at the boundaries between stages?
- Which bounds or counterexamples would establish optimality for the selected objective?
- How can a single large implementation produce multiple claims that can each be verified independently?
