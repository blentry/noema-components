# Mechatronic and cyber-physical systems

## Intended Result

For mechatronic and cyber-physical systems, connect the goal, models, implementation, verification, and feedback in one executable process with explicit boundaries and supporting evidence.

## The practical problem

Inverted pendulums, pumping stations, robots, and laboratory instruments all require engineers to coordinate physical models, control logic, and timing at interfaces.

## Inputs

- The goal, its boundaries, and what is already known about the conditions for acceptance.
- Available models, data, materials, constraints, and tooling environment.
- Versions, assumptions, and external decisions that the project must preserve.

## Deliverables

- An explicit process definition for the chosen question.
- A record of the inputs, outputs, preconditions, checks, and status of each stage.
- Models, data, designs, reports, or evidence packages for the next stage.

## Scope

This process applies to systems that combine sensors, actuators, controllers, and a physical plant.

## Development workflow

```mermaid
flowchart LR
    A["Requirements and operating conditions"] --> B["Plant and environment models"] --> C["Energy and signal interfaces"] --> D["Control and state behavior"] --> E["Parameter identification"] --> F["Closed-loop simulation"] --> G["Robustness and limits"] --> H["Commissioning and handover"]
```

Requirements and operating conditions → Plant and environment models → Energy and signal interfaces → Control and state behavior → Parameter identification → Closed-loop simulation → Robustness and limits → Commissioning and handover

## Related Method Designs

`method-02-system-boundary`, `method-05-interface-closure`, `method-08-state-behavior`, `method-13-dynamic-simulation`, `method-12-parameter-identification`, `method-16-uncertainty-propagation`, and `method-21-commissioning-debugging`

These design references suggest deliverables that a process author can connect. An executable component declares the selected calls and bindings. The complete component can also be called from another explicit process.

## Implementation Choices

OpenModelica, FMI/FMPy, SciPy, and OpenMDAO.

The author selects a backend and declares its inputs, outputs, effects and checks. An offered replacement is evaluated against the same semantic and verification responsibilities.

## Public methods, frameworks, and case studies

Arcadia, SysML v2, FMI, OpenModelica, and OpenMDAO.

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

A project to develop a mechatronic or cyber-physical system has a clear goal and the materials needed to proceed. The team produces intermediate deliverables in sequence and pauses at key stages to check preconditions and evidence.

## Counterexample

A project has only a vague name, omits the scope of its goal, lacks observable inputs, or calls for every real-world conclusion in a single step.

## Evidence and Progress

Claims report `pass`, `fail`, `conditional`, `unknown` or `conflict` within their declared scope. Missing evidence leaves a claim unknown. Outstanding assumptions keep its conclusion conditional. Applicable opposing evidence remains visible as a conflict.

The process status `waiting` identifies a pending typed question or observation. A completed process can contain any claim verdict. The fixed case states what evidence and outcome it expects.

## Reuse across domains

Other processes can share `method-02-system-boundary`, `method-05-interface-closure`, `method-08-state-behavior`, `method-13-dynamic-simulation`, `method-12-parameter-identification`, `method-16-uncertainty-propagation`, and `method-21-commissioning-debugging`. An implementation from a related domain can also take the place of an individual stage. This process is particularly useful for systems that combine sensors, actuators, controllers, and a physical plant.

## Open implementation questions

- How should the deliverables on this process card map to stable concepts and ports?
- How should the process describe interchangeable implementations and evidence requirements at the boundaries between stages?
- Which bounds or counterexamples would establish optimality for the selected objective?
- How can a single large implementation produce multiple claims that can each be verified independently?
