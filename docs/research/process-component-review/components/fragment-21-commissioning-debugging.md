# Commissioning, troubleshooting, and handover

## What this fragment promises

Narrow down a problem by tracing the connections among models, implementations, logs, observations, and fault hypotheses.

## The practical problem

The simulation passes, but the integrated system fails in testing or in the field. The team lacks a troubleshooting procedure it can reuse.

## Inputs

Symptoms, logs, states, models, observations, and known changes.

## Deliverables

A fault tree or set of hypotheses, experiments to reproduce the fault, results of corrective work, and unresolved issues.

## Scope

This fragment applies to control equipment, electronics, software, instruments, and field installations.

## Development workflow

```mermaid
flowchart LR
    A[Inputs and preconditions] --> B[Develop a candidate model or design]
    B --> C[Run checks or analyses]
    C --> D[Deliver results and state their scope]
    D --> E[Record evidence and limitations]
```

## Direct component references

First consider the relevant parts of `fragment-01-intent-clarification`, `fragment-02-system-boundary`, `fragment-05-interface-closure`, or `fragment-24-evidence-package`. None is a mandatory prerequisite. The goal and the inputs determine the actual dependencies.

## Alternative implementations and open-source backends

Prefer implementations that run offline and produce machine-readable results. At publication, pin the chosen backend by the digests of its materials. Other implementations should be able to fulfill the same contract.

The backend produces materials or runs checks. Noema links the inputs and deliverables to the scope of the evidence and the status of the work.

## Public methods, frameworks, and case studies

OpenModelica/FMI, Python debugging tools, OpenPLC, and test fixtures.

These sources inform the choice of method and explain its limits. The current project still needs evidence for its own results.

## Composition in Noema

The fragment provides a deliverable within a route and can call other fragments recursively. The parent route needs no knowledge of the internal algorithm or file layout. Implementations are interchangeable as long as they honor the same contract for inputs, outputs, scope, and evidence.

## Automated checks

- Are all inputs present, with consistent types, units, ranges, and versions?
- Did the run follow the declared steps and use pinned materials and tools?
- Does the result follow the required format, with complete digests, logs, and links to evidence?
- Do the applicable rule checks, simulations, or independent comparisons pass on replay?

## Questions requiring external evidence or expert judgment

- Does the fragment fit the problem at hand?
- Do the model, sampling plan, or thresholds represent the real-world goal?
- Does the result provide enough support to proceed to the next stage or make a real-world decision?

## Example

An engineering task has well-defined inputs, observable outputs, and clear limits on where its results apply.

## Counterexample

The request names only a broad topic, supplies no input materials, identifies no checkable output, or asks the fragment to make the final professional judgment on the user's behalf.

## Failure, uncertainty, and waiting states

- `rejected` means an input requirement or hard constraint was violated.
- `unknown` means the scope, materials, or evidence are insufficient to reach a conclusion.
- `waiting` means the task needs an external decision, additional materials, or an on-site observation.
- `pass` means the work is complete and the evidence supports the result within the stated scope.

## Reuse across domains

The fragment is reusable in control equipment, electronics, software, instruments, and field installations. At least two routes can call it, and it can be combined with requirements clarification, interface closure, and evidence package delivery.

## Open implementation questions

- How should the deliverables on this card map to stable concepts and ports?
- Which results can be verified independently, and which need interpretation by the parent route?
- How can alternative implementations preserve the same semantics?
