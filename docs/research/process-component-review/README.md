# Reviewing engineering routes and components across domains

## Purpose

These design proposals explore a practical question. Given a complex engineering goal, how should Noema use the available materials and evidence to build an executable route step by step and reuse work that has already been verified?

Processes, capabilities, algorithms, and tools can overlap. Each card describes one proposed unit of knowledge with its own deliverable, boundaries, and evidence requirements.

## Current status

- The [qualification basis](../../qualification/basis.md) lists the formally qualified components, their fixed cases, and the limits of their applicability.
- This directory contains no executable components or JSON-LD publication graphs.
- All routes and work fragments in this directory require author review.
- Public methods, standards, and open-source software serve only as design references, sources of scope limits, or interchangeable backends.

## Core design

Each component answers four questions.

1. What does it deliver that someone can check independently?
2. What inputs, preconditions, and resources does it need?
3. Where does it apply, and when must it report an unknown result or wait for more information?
4. How can a larger route use its results?

A route connects several deliverables to meet a specific goal. The route itself can serve as a deliverable within a larger route. A run is one instance of a route using a particular set of materials. Evidence supports only the claims explicitly stated and carries its own scope, provenance, and limitations.

## Contents

- The [coverage matrix](coverage.md) identifies the domains and cross-domain combinations under review.
- The [source register](sources.md) explains how the proposals use public methods, standards, and open-source backends.
- The [candidate component cards](components/README.md) cover 12 end-to-end routes and 25 reusable work fragments.
- The work fragments, from [clarifying intent](components/fragment-01-intent-clarification.md) to [recording an external decision](components/fragment-25-external-decision.md), describe deliverables that different routes can share.
- The [cross-domain compositions](compositions/README.md) show how routes fit together.
- The [evidence review guidelines](evidence/README.md) describe the checks required before admission to the library.

## Review sequence

Start with the coverage matrix. Read the route cards to see whether each goal has a complete path from start to finish. Then examine the work fragments for genuine reuse across routes. Finish with the cross-domain compositions and the evidence review guidelines.

Give priority to three questions during review.

- Do multiple cards define the same deliverable?
- Does a route make a firm promise about something no one can check?
- Is a fragment so narrowly scoped that it works for only one case or tool?

## Card structure

Each card states its promise, the problem it addresses, its inputs, deliverables, and scope. It includes a flowchart and describes dependencies, alternative implementations, public sources, and how the component fits into a route. It distinguishes automated checks from questions requiring outside judgment, gives an example and a counterexample, and covers failure and waiting states, reuse across domains, and open implementation questions.
