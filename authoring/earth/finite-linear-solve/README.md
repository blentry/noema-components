# Bounded linear models, candidates and proofs

The two `6.0.0` revisions share the model syntax in [linear_model.py](linear_model.py). Their solution and verification logic is independent. In the domain component's `dependencies`, set `finite-linear-solve` to `urn:noema:component:finite-linear-solve:6.0.0` and declare `imports: {"finite-linear-solve":["model"]}`. The offline runner places the exported file in `../finite-linear-solve/`, a sibling of the domain entry point's directory. The model file uses only the Python standard library.

```python
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "finite-linear-solve"))
from linear_model import program, row, variable

model = program(
    {"z": variable(1, 8, "m")},
    {"cap": row({"z": 3}, "<=", 10, "m")},
    {"z": -2},
    unit="credit",
    offset=8,
)
```

`variable(lower, upper, unit, domain="continuous")` also accepts the domain `integer`. Both bounds must be finite and inclusive. Equal bounds fix a variable. `row(terms, sense, rhs, unit)` supports `<=`, `=` and `>=`. `program(variables, constraints, terms, *, unit, offset=0)` minimizes an affine cost.

Every row, variable and objective declares a unit. A coefficient has the unit of the row or objective divided by the unit of the variable. The modeler handles unit conversions and decides whether the integer domain reflects the actions available in practice. Values may be integers, finite decimals or fractions of the form `"a/b"`. `rational(value)` reads decimal text into a `Fraction`. `number(fraction)` returns an integer or a fraction string.

Use the concept prefix `urn:noema:concept:` when composing components. The domain component produces a `FiniteLinearProgram`. The solver receives it at `request` and projects `report.value` to `FiniteLinearCandidate`. It uses SciPy HiGHS to solve the original model and its continuous relaxation separately. Reconstructing rational values does not guarantee that they satisfy the original model. Failure to find a candidate cannot prove infeasibility.

Pass the model and candidate directly to `request` and `candidate` on [finite-linear-proof](../finite-linear-proof/) to obtain a `FiniteLinearProof`. An external caller can also supply a candidate such as the following.

```json
{"point":{"z":"10/3"},"cost":"4/3","dual":{"cap":"-2/3"}}
```

The `point` must specify every variable. `cost` is the value to check. The optional `dual` must include one multiplier per constraint, with 0 for unused rows. An `alternative` point over the same variables can serve as a counterexample. The [solver cases](cases.json) and [proof cases](../finite-linear-proof/cases.json) show complete inputs.
