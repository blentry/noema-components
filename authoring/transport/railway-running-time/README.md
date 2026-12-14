# Train running time over a route

## Scope and inputs

The component uses only the Python standard library to compute a longitudinal speed envelope for one train on a route divided into sections. Each section supplies length, grade and speed limit. The train data supplies mass, Davis resistance coefficients, maximum tractive effort, maximum traction power and maximum braking force. The output includes route distance, running time, speeds at the nodes, times by segment and traction energy at the wheels.

The `request` input port uses the request structure in [cases.json](cases.json). Give length in m, speed in m/s, mass in kg, force in N and power in W. Enter grade as a dimensionless fraction, for example `0.01` for 1%. Davis resistance is `A + B*v + C*v^2`, with coefficient units of N, N/(m/s) and N/(m/s)^2, respectively.

`prepare.py` reads the actual mass `mass_kg` and equivalent rotating mass `rotating_mass_kg` from `train`. The latter defaults to zero. The workflow uses `n:Invoke` to generate the [longitudinal model](../longitudinal-balance/README.md) once. It binds `report.value` to `inputs.balance` in the local `run.py` and keeps the original request in `inputs.request`. See `_solve` in [test_component.py](test_component.py) for a direct local call.

## Assumptions and numerical method

The component subdivides the route into cells no longer than `step_m` and evaluates Davis resistance and available tractive effort at each midpoint. Under the small-grade approximation, the gravity projection equals `grade`. Only actual mass contributes to weight.

The shared model computes accelerations from braking force and tractive effort separately. A backward pass from the destination constructs the braking speed envelope. A forward pass from the origin computes the speeds reachable under traction. Each cell takes `2*dx/(v0+v1)`. The component recovers wheel force from the actual speed change and accumulates the positive work returned by the shared model over the route. The output is mechanical energy at the wheels. It excludes motor and inverter efficiencies, regenerative braking and auxiliary load effects.

Supply resistance coefficients and traction and braking limits appropriate to the train and route. This one-dimensional model supports operating plan studies. It excludes curve resistance, tunnel pressure waves, the traction power network, signaling, longitudinal shocks within the train and safety certification.

## Qualification cases

The 3 cases in `cases.json` derive their references independently from analytical kinematics with constant acceleration, deceleration and resistance. They check whether the numerical implementation reproduces force balance, speed limits, acceleration and braking distances, running times and wheel work. The references come from neither external measurements nor FRA simulator results. `oracle.py` derives closed-form references from the inputs and compares them with both the supplied references and the results. `check.py` separately checks the speed profile, route coverage, force, power and braking limits, and the time and energy recomputed from the profile.

The last two cases have identical speed profiles and running times of 110 s. In the third case, tractive effort and resistance both increase by 20 kN and braking force decreases by 20 kN. Acceleration over 100 m and cruising over 1800 m together require an extra 38 MJ of positive work. Braking over 100 m contributes no positive work. Checking speed and running time alone would miss an energy error.

## Sources, licenses and environment

- FRA, *The USDOT/TSC Train Performance Simulator*. This official report describes train performance simulation using Newton's laws, train resistance, tractive effort and braking force. It documents speed-dependent resistance formulas. The simulator is separate from this implementation and supplies no benchmark results for these cases.
- W. J. Davis, *The Tractive Resistance of Electric Locomotives and Cars*, General Electric Review, October 1926. The FRA record in the National Transportation Library identifies this work as public domain. It is an early source for the empirical resistance equation. Callers supply SI coefficients. The component takes no defaults from the Davis paper.
- The component authors wrote the code under the MIT License. At runtime it uses `resources/balance.py` exported by the longitudinal model revision. The independent checks and analytical comparison do not import that implementation.
- The runtime requires the Python 3.10+ standard library with no third-party distributions.

See [research.md](research.md) for the detailed source review.
