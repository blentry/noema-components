# Finite held-input schedule screen

For each supplied schedule and each present required scenario, join their disjoint
named input channels. Use the same continuous linear model, initial state, step
size and coordinate policy for every pair. Supply between one and 64 required
pairs, rectangular nonempty finite sequences, and a nonnegative per-plan cost
in a single unit. The caller supplies the physical meaning, plan costs and any
additional exclusion witnesses. These premises are not inferred from state names.

`expand` emits a finite list. Each `repeat` iteration calls `held-sequence`,
then `sampled-window-limits` on that trajectory. `criteria` builds a requirement
for each upper and lower bound, each scenario's exclusion gate, and total cost.
Every value points back to a cited witness. `engineering-study` evaluates the
constraints and computes the one-objective frontier. The final reconciliation
checks the actual joins, limits, evidence links, comparison and returned choice.
It does not replace any of the three upstream verifiers.

`rows` exposes each sampled trajectory and its window report. `decision.status`
is `selected`, `tie`, `infeasible` or `incomplete`. Only `selected` yields a
single plan. Missing scenarios preclude a choice. No interpolation or search
outside the submitted set is supported. Integrity of this finite comparison
does not certify physical applicability, absence of intersample violations or
correctness of a domain-specific exclusion. A real task needs its own physical
model and checks. See the declaration for worked integrator examples.

Use `export_bundle` with the selected component to deliver the entire pinned
process and dependency closure. Import it into a new project, configure the
`mechanics` profile for the numerical calls, and supply new `model`, `study`
and `policy` values. The local assembly and reconciliation functions themselves
use only the Python standard library. The bundle carries no active evidence.
