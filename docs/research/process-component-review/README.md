# Reviewing engineering processes and components across domains

## Purpose

These design proposals explore how authors can compose engineering processes from explicitly selected methods and identify the evidence needed at each step.

Processes, capabilities, algorithms, and tools can overlap. Each card describes one proposed unit of knowledge with its own deliverable, boundaries, and evidence requirements.

## Current status

- The [qualification basis](../../qualification/basis.md) explains how to inspect fixed cases, their evidence and applicability limits.
- These cards describe proposed designs. Executable definitions use `noema.component/1`.
- All processes and reusable methods in this directory require author review.
- Public methods, standards, and open-source software serve only as design references, sources of scope limits, or interchangeable backends.

## Core design

Each component answers four questions.

1. What does it deliver that someone can check independently?
2. What inputs, preconditions, and resources does it need?
3. Where does it apply, and when must it report an unknown result or wait for more information?
4. How can a larger process use its results?

A process connects several deliverables to meet a specific goal. The process itself can serve as a deliverable within a larger process. A run is one instance of a process using a particular set of materials. Evidence supports only the claims explicitly stated and carries its own scope, provenance, and limitations.

## Contents

- The [coverage matrix](coverage.md) identifies the domains and cross-domain combinations under review.
- The [source register](sources.md) explains how the proposals use public methods, standards, and open-source backends.
- The [candidate component cards](components/README.md) cover 12 end-to-end processes and 25 reusable methods.
- The reusable methods, from [clarifying intent](components/method-01-intent-clarification.md) to [recording an external decision](components/method-25-external-decision.md), describe deliverables that different processes can share.
- The [cross-domain compositions](compositions/README.md) show how processes fit together.
- The [evidence review guidelines](evidence/README.md) describe the checks to consider when publishing a component.

## Review sequence

Start with the coverage matrix. Read the process cards and reusable methods as design references, then inspect their concrete inputs, deliverables, counterexamples and evidence limits. Finish with the cross-domain compositions and evidence review guidelines.

Give priority to three questions during review.

- Do multiple cards define the same deliverable?
- Does a process make a firm promise about something no one can check?
- Is a method so narrowly scoped that it works for only one case or tool?

## Card structure

Each card states its promise, the problem it addresses, its inputs, deliverables, and scope. It includes a flowchart and describes dependencies, alternative implementations, public sources, and how the component fits into a process. It distinguishes automated checks from questions requiring outside judgment, gives an example and a counterexample, and covers failure and waiting states, reuse across domains, and open implementation questions.
