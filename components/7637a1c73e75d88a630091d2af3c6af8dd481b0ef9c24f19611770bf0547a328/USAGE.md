# Linear transitions with held inputs

Select the exact revision of `urn:noema:component:held-linear-transition` and supply the continuous model as `inputs.request`. The transition is in `outputs.report.value`. For repeated local use, call `operate` with `operation="deliver"` and `arguments={"component":ref,"group":"transition","destination":destination}`. Open the project with the selected library configured. `ref` is the component's exact `{id, revision}`. The resulting `delivery.json` records files, entry points, environments and licenses. Run this example in the delivery directory using the declared Python, NumPy and SciPy versions.

```python
from runpy import run_path

transition = run_path("held-linear-transition/resources/transition.py")["transition"]
check = run_path("held-linear-transition/check.py")["check"]
model = {
    "A": [[-0.5]], "state_units": ["K"], "dt_s": 2, "hold": "zoh",
    "channels": [{"name": "heat", "unit": "W", "column": [0.25]}],
    "conditions": ["Fixed ambient temperature."],
}
value = transition(model)
if not check({"result": value}, {"inputs": {"request": model}}):
    raise ValueError("The independent integration disagrees")
temperature = value["F"][0][0] * 1.0 + value["G"]["heat"][0] * 2.0
```

`A` multiplies the state in `dx/dt = A x + sum(b_j u_j)`. Each `column` is a vector `b_j` in state order. Give one unit per state and one unit per named channel. An entry in row `i` of any coefficient column has the unit of `x[i]` per second per unit of its multiplier. The caller must supply coefficients in these coordinates. Labels are retained without conversion. Use `1` for a dimensionless quantity.

For an input held constant from `t` up to but excluding `t+dt_s`, compute `x_next = F x + sum(G[name] u[name])`. Pair columns and input values by name. Keep `state_units`, `channel_units`, `dt_s`, `hold` and `conditions` with the result. A different period or continuous model requires a new transition. The method also works for singular `A` because the augmented matrix exponential advances state and held inputs together.

The checker integrates each basis with DOP853 and compares every coefficient at absolute tolerance `2e-11` and relative tolerance `2e-9`. Poorly scaled or stiff problems may need a different numerical check. A successful check establishes agreement for this model and sample interval. The caller remains responsible for the physical model and applicability of its conditions.
