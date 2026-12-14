# Scientific instruments

## Goal of the composition

Bring mechatronics, electronics, software, data, and experimental methods together in a traceable route for a single engineering goal.

## Constituent routes

- [Mechatronic and cyber-physical systems](../components/route-02-mechatronic-cyberphysical-system.md)
- [Electronic products and PCB design](../components/route-03-electronics-and-pcb.md)
- [Software, AI, data, and digital services](../components/route-12-software-ai-data-service.md)
- [Healthcare, pharmaceuticals, food, and consumer chemicals](../components/route-10-health-pharma-food-chemicals.md)

## Main deliverables

Sample traceability, the measurement system, calibration, data acquisition, analysis, and an uncertainty assessment.

## Route

```mermaid
flowchart LR
    A[Goal and boundaries] --> B[Decompose the system across domains]
    B --> C[Define interfaces and shared models]
    C --> D[Analyze or implement each part in its domain]
    D --> E[Verify the integrated system]
    E --> F[Archive evidence by domain]
    F --> G[Make the integration decision]
```

Scientific question → Sample and measurement boundaries → Mechanical and electronic architecture → Calibration and sampling → Data processing → Independent reference → Uncertainty → Evidence delivery

## Critical interfaces

The scope of the conclusions must be consistent with the calibration range, sample representativeness, measurement uncertainty, and version of the data processing method.

## Candidate fragments referenced directly

- `fragment-01-intent-clarification`
- `fragment-02-system-boundary`
- `fragment-05-interface-closure`
- `fragment-04-design-trade-study`
- `fragment-24-evidence-package`
- Include fragments for dynamic simulation, field analysis, state behavior, risk analysis, and monitoring where they match the needs of the constituent routes.

## Limits of the evidence

Each domain retains its own claims and supporting evidence. A joint run can add only an explicitly stated claim about integration. A finding about mechanics, control, software, or safety cannot automatically stand in for a finding in another domain.

## Composition in Noema

The composition starts from one goal and assigns deliverables to the domain routes. The routes connect shared objects through stable concepts, ports, units, and explicit relationships between times and states. Each route can independently return `pass`, `unknown`, `waiting`, or `rejected`. Integration can proceed only when the evidence meets the requirements of the goal.

## Scope

Use this composition for projects with real interfaces between domains, where the team can model or simulate the system offline and defer real-world verification to an explicit checkpoint. For a problem confined to one domain, use a smaller route or fragment directly.

## Open implementation questions

- How can shared concepts and domain terminology stay stable while covering a broad range of applications?
- How can individual results from a combined model serve as independent evidence for each domain?
- How can the search avoid generating the same deliverable more than once?
