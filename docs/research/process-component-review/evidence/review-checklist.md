# Component review checklist

## Deliverable

- [ ] The component has a deliverable that can be checked independently.
- [ ] The deliverable goes beyond renaming a single case.
- [ ] Stable concepts, ports, or materials can represent both inputs and outputs.
- [ ] The description makes clear when the component fails, returns an unknown result, or waits.

## Scope

- [ ] The limits of applicability can be checked.
- [ ] The assumptions, units, time and length scales, and level of model detail are explicit.
- [ ] The counterexample explains why the component does not apply.
- [ ] The review compares the component with candidates that have broader or narrower scopes.

## Evidence

- [ ] Each major claim has an identified source of evidence.
- [ ] The scope of the evidence matches the scope of the claim.
- [ ] The description explains the independent reference, replay, or cross-check.
- [ ] When evidence is insufficient, the component reports an unknown result or waits.

## Composition

- [ ] Dependencies rely on stable relationships between inputs and outputs.
- [ ] The composition works independently of any component's internal file names.
- [ ] Each cross-domain connection specifies units, semantics, states, and resource relationships.
- [ ] The process can use a different implementation without changing the higher-level goal.
