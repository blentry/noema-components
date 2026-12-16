# Operational monitoring and feedback

## Intended Result

Use incoming operational data to track system state, detect deviations and anomalies, and inform the next round of improvements.

## The practical problem

New operating conditions arise after release, but the observations never reach the design team or enter the evidence record.

## Inputs

Operational metrics, events, thresholds, models, observations, and versions.

## Deliverables

Monitoring results, drift assessments, alerts, proposed updates, and links to evidence.

## Scope

This method applies to equipment, buildings, energy systems, software services, and environmental systems.

## Development workflow

```mermaid
flowchart LR
    A[Inputs and preconditions] --> B[Develop a candidate model or design]
    B --> C[Run checks or analyses]
    C --> D[Deliver results and state their scope]
    D --> E[Record evidence and limitations]
```

## Related Method Designs

Related design notes cover `method-01-intent-clarification`, `method-02-system-boundary`, `method-05-interface-closure` and `method-24-evidence-package`. The author selects the methods needed for this use and declares their calls and input bindings.

## Implementation Choices

Prefer implementations that run offline and produce machine-readable results. At publication, pin the chosen backend by the digests of its materials. Other implementations should be able to fulfill the same contract.

The backend produces materials or runs checks. Noema links the inputs and deliverables to the scope of the evidence and the status of the work.

## Public methods, frameworks, and case studies

PROV-O, time series databases, Python, R, and QGIS.

These sources inform the choice of method and explain its limits. The current project still needs evidence for its own results.

## Composition in Noema

An author can express this method as a component with explicit inputs, outputs and claims. A parent component can call it and bind its returned values. A replacement needs compatible contracts, effects and verification responsibilities. The new run supplies its own evidence.

## Automated checks

- Are all inputs present, with consistent types, units, ranges, and versions?
- Did the run follow the declared steps and use pinned materials and tools?
- Does the result follow the required format, with complete digests, logs, and links to evidence?
- Do the applicable rule checks, simulations, or independent comparisons pass on replay?

## Questions requiring external evidence or expert judgment

- Does the method fit the problem at hand?
- Do the model, sampling plan, or thresholds represent the real-world goal?
- Does the result provide enough support to proceed to the next stage or make a real-world decision?

## Example

An engineering task has well-defined inputs, observable outputs, and clear limits on where its results apply.

## Counterexample

The request names only a broad topic, supplies no input materials, identifies no checkable output, or asks the method to make the final professional judgment on the user's behalf.

## Evidence and Progress

Claims report `pass`, `fail`, `conditional`, `unknown` or `conflict` within their declared scope. Missing evidence leaves a claim unknown. Outstanding assumptions keep its conclusion conditional. Applicable opposing evidence remains visible as a conflict.

The process status `waiting` identifies a pending typed question or observation. A completed process can contain any claim verdict. The fixed case states what evidence and outcome it expects.

## Reuse across domains

The method is reusable in equipment, buildings, energy systems, software services, and environmental systems. An author can call it from a domain process and explicitly connect it to requirements, interface checks or evidence delivery.

## Open implementation questions

- How should the deliverables on this card map to stable concepts and ports?
- Which results can be verified independently, and which need interpretation by the parent process?
- How can alternative implementations preserve the same semantics?
