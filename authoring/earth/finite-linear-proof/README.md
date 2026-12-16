# Independent proofs for bounded linear programs

Select `urn:noema:component:finite-linear-proof` at its exact content revision and supply `inputs.request` and `inputs.candidate` in the [model format](../finite-linear-solve/README.md). The verifier recomputes five judgments exactly without importing SciPy or the solver. Its [definition](component.json) declares scoped claims under `urn:noema:scope:bounded-linear` with the relation prefix `urn:noema:relation:`. Each item in `outputs.report.value` retains its own scientific verdict. The integrity check validates the calculation separately.

For `feasible` and `optimal`, `{"input":"candidate","pointer":"/point"}` identifies the candidate point in the proposition. The proof inputs still include the cost, multipliers and any counterexample. The fixed cases `feasible-without-bound` and `strict-counterexample` ask about the same point `z=2` in the same model. Adding `z=3` changes optimality from `unknown` to `fail` while feasibility stays `pass`. Cost consistency and the relaxation bound use the entire candidate record.

| Relation | Final path segment | Basis for the judgment |
| --- | --- | --- |
| `feasible` | `feasible` | Check every variable's bounds and integer domain and every constraint row. List each violation. |
| `cost-consistent` | `cost` | Compare the recomputed affine objective with the stated cost. Even an infeasible point can have a correctly reported cost. |
| `relaxation-bound` | `lower_bound` | Derive a continuous lower bound from the original model and multipliers independently of any claimed bound. |
| `integer-cost` | `integer_cost` | The constant, including fixed contributions, is an integer. Each nonzero variable term has an integer coefficient and an integer variable. This test depends only on `model`. |
| `optimal` | `optimal` | An infeasible point fails. A feasible point with consistent cost passes if it attains a valid lower bound. A strictly cheaper feasible point disproves optimality. Otherwise the verdict is unknown. |

Consider minimizing `c*x+k` with rows comparing `A*x` to `b` and box bounds `l<=x<=u`. Assign nonnegative multipliers to `>=` rows and nonpositive multipliers to `<=` rows. Equality multipliers are unrestricted. Every feasible point satisfies `y*A*x>=y*b`. With `r=c-y*A`, this gives

```
c*x+k >= y*b+k + sum(min(r_i*l_i, r_i*u_i)) = L
```

This inequality holds even for the continuous relaxation. The multipliers need not be optimal. If an independent check establishes that costs are integral, the lower bound `L` for the original problem can be tightened to `ceil(L)`. A feasible cost alone cannot establish optimality if multipliers are missing, their signs are incorrect or a gap remains without proof of integrality.

The integrality test gives a sufficient condition only. It does not derive consequences of arbitrary combinations of constraint rows. The absence of a candidate cannot prove infeasibility. The fixed references cover finite instances only and say nothing about physical assumptions outside the model. For background see Chapter 5 of Boyd and Vandenberghe's *Convex Optimization*. The derivation above specifies the sign conventions and proof used here.
