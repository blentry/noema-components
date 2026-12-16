# Evidence review

## Minimum evidence requirements

Every proposed component must answer the following questions.

- What is the claim?
- Which output does it concern, and under what conditions does it apply?
- Which inputs, models, tools, versions, and parameters did the run use?
- Which check or observation produced the evidence?
- How far does the evidence support the claim?
- Under what circumstances are `unknown` and `waiting` the only possible outcomes?

## Reviewing a Component

Automated checks can verify identities, references, versions, input and output ports, units, scope, and whether all dependencies resolve. They can also check material digests, hashes, execution logs, and result formats. Within the stated scope, a system can repeat deterministic checks, compare results against independent references, and run simulations and verifiers.

Authors or domain experts must still judge whether the goal is reasonable, the boundaries are adequate, and the model assumptions hold in practice. They must also weigh the risk, decide whether the evidence supports the decision at hand, and assess the value of reusing the component over time.

## Judgments and Progress

- `pass` means the available evidence supports the claim within the stated scope.
- `unknown` means unresolved gaps in the materials, scope, evidence, or semantics prevent a conclusion.
- `fail` means the evidence refutes the scoped claim.
- `conditional` identifies a conclusion that depends on outstanding conditions.
- `conflict` retains incompatible evidence for the same proposition.

The process status `waiting` indicates a pending question or observation. A `completed` process can have any of these claim verdicts.

## Limits on reuse

Reuse evidence only within its explicitly stated scope. A passing result for one parameter value, model, sample population, or tool version does not by itself establish that the component will pass for another. A selected method supplies a process; it does not widen the evidence scope.
