# Scientific instruments

## Goal of the composition

Bring mechatronics, electronics, software, data, and experimental methods together in a traceable process for a single engineering goal.

## Constituent processes

- [Mechatronic and cyber-physical systems](../components/process-02-mechatronic-cyberphysical-system.md)
- [Electronic products and PCB design](../components/process-03-electronics-and-pcb.md)
- [Software, AI, data, and digital services](../components/process-12-software-ai-data-service.md)
- [Healthcare, pharmaceuticals, food, and consumer chemicals](../components/process-10-health-pharma-food-chemicals.md)

## Main deliverables

Sample traceability, the measurement system, calibration, data acquisition, analysis, and an uncertainty assessment.

## Process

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

## Related Method Designs

- `method-01-intent-clarification`
- `method-02-system-boundary`
- `method-05-interface-closure`
- `method-04-design-trade-study`
- `method-24-evidence-package`
- Include methods for dynamic simulation, field analysis, state behavior, risk analysis, and monitoring where they match the needs of the constituent processes.

## Limits of the evidence

Each domain retains its own claims and supporting evidence. A joint run can add only an explicitly stated claim about integration. A finding about mechanics, control, software, or safety cannot automatically stand in for a finding in another domain.

## Composition in Noema

The root process calls the chosen domain components and explicitly connects their ports, units, shared objects, times and states. Read each claim in its own scope and check the integration requirements separately.

## Scope

Use this composition for projects with real interfaces between domains, where the team can model or simulate the system offline and defer real-world verification to an explicit checkpoint. For a problem confined to one domain, use a smaller process or method directly.

## Open implementation questions

- How can shared concepts and domain terminology stay stable while covering a broad range of applications?
- How can individual results from a combined model serve as independent evidence for each domain?
- Which steps can share the same result and source event?
