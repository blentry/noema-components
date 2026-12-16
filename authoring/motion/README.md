# Sampled position control and standalone controllers

These studies cover simulations only. Each stage uses one fixed controller across the specified finite set of scenarios. The plant and controller states start at zero. At each sample the controller receives only the current time, current reference, drive-side position and its own internal state. Only the test bench has access to the disturbance, actual inertia, true load-side state and future trajectory.

## From physical inputs to a controller

| Stage | Engineering input concept | State order | Applied loads and units |
| --- | --- | --- | --- |
| [Linear stage](motion-linear/component.json) | `LinearPositionTable` | Displacement, velocity | Both the drive force and the disturbance pulse act on the carriage. Force is in N and displacement in m. |
| [Rigid rotary stage](motion-rotary/component.json) | `RigidRotaryStage` | Angle, angular velocity | Both torques act on the rotor. Torque is in N m and angle in rad. |
| [Compliant rotary stage](motion-transmission/component.json) | `CompliantRotaryStage` | Drive angle, drive angular velocity, load angle, load angular velocity | The command torque acts on the drive side and the disturbance torque on the load side. Both use the same positive direction. |

All concepts use the prefix `urn:noema:concept:`. Select [motion-control](../studies/motion-control/component.json) as the explicit root. Set `inputs.device` to `linear`, `rotary` or `transmission` and supply the matching physical request under that input name. The [study acceptance driver](../../tools/accept_studies.py) reads it from the corresponding component's fixed case and executes the declared model, design and verification calls. Each dynamics model supplies two separate projections.

- `MotionDesignRequest` contains the nominal model, sample period, actuator limit and design weights. It excludes the scenario array.
- `MotionBench` contains the sample period, step count, actuator bounds, scoring thresholds and a model for each scenario. Supply a `MotionController` alongside it to test an existing control law directly.

The plant follows `dx/dt = A x + b u + e d`, where `u` is the applied command and `d` is a separately injected pulse. The row vector `sense` multiplies the state to produce the sole sensor reading. The row vector `load` gives the position used for scoring. On the compliant stage, the shaft transmits a torque of `k (theta_m - theta_l) + c (omega_m - omega_l)`. The model subtracts it from the drive side and adds it to the load side. Angles are unwrapped. The model assumes direct transmission with no gearing, backlash or dry friction.

## Design and verification

The [designer](motion-design/component.json) and [verifier](motion-verify/component.json) pin the [same transition implementation](held-linear-transition/resources/transition.py) as a driver resource and delivery dependency. Select their exact content revisions. The designer specifies only `command`. The bench supplies separate `command` and `disturbance` columns, retrieves them by name and applies each to its own input. The [transition contract](held-linear-transition/USAGE.md) also covers linear systems outside motion control. A scalar temperature model and a singular two-input system have closed-form [qualification cases](held-linear-transition/component.json).

The [general design procedure](motion-design/run.py) obtains the nominal discrete matrices `F, G` for a zero-order hold. For a constant position reference, the equilibrium solution at unit load position supplies the feedforward term. The discrete LQR uses a state penalty of `diag(q)` and a command penalty normalized to 1. A dual Riccati equation gives the prediction covariance and the gain for correcting the estimate with the current position measurement. `diag(w)` provides tuning weights relative to unit sensor variance. The specified scenarios use exact position samples. The design procedure solves Riccati equations. Its checker integrates the nominal continuous model independently using DOP853, verifies closed-loop matrix identities and tests the control law on every basis vector.

The controller input vector `v` is `[reference, measured_position]`. Its state `z` starts at zero. The controller computes `u = clip(C z + D v, -limit, limit)` and returns `z_next = A z + B v` and `u`. The predictor uses the linear command before clipping. The plant receives the clipped command. This design includes neither anti-windup nor actuator dynamics. The nominal closed-loop poles apply only to the unsaturated linear model. Changes to the period, units, measurement conditions or scenarios require fresh verification.

The linear stage uses `q=[160000,784]` and the rigid rotary stage uses `q=[196,0.64]`. Both set the observer process weights for position and velocity to `[0.0001,10000]`. On the compliant stage, `q=[0,0.25,36,0.36]` gives zero direct penalty to the drive angle and assigns costs to the load angle and both velocities. Both state pairs use the same observer weights as above. Trial runs with the public nominal models and limits led to these fixed candidate values. Their optimality remains unproven.

The [closed-loop replay](motion-verify/run.py) advances the state one sample at a time using the discretized matrices. The [independent implementation](motion-verify/check.py) uses a standard-library RK4 integrator to integrate the continuous dynamics for each basis vector in 32 substeps per sample. It independently constructs the transition and recomputes every command, load trajectory and metric. Comparisons use an absolute tolerance of `2e-9` and a relative tolerance of `2e-8`. Verdicts must match exactly. Product verification also runs the deployed `controller.py`.

Scoring includes time zero and the final boundary. The command is sampled at the left endpoint of each interval and held for one sample period. Disturbance intervals include the left endpoint and exclude the right. For a signed reference `r` and load position `y`, the overshoot ratio is `max(0,max(y/r-1))`. Settling time is the first sample time from which the relative error stays within the 2% band. It is `null` if the response never settles. Steady-state error is the largest absolute relative error over the final 0.2 seconds, including both endpoints. All metric limits are inclusive.

The verdict for `urn:noema:relation:meets-position-limits` covers only the fixed controller and the listed tests. It excludes peaks between samples, continuous parameter ranges and physical hardware performance.

## Test an existing controller program

Fixed matrices may not represent a controller exactly if it shapes the reference over time or updates its state with the clipped command. The verifier provides the [bench delivery group](motion-verify/USAGE.md). Discover its component, select the exact `{id, revision}` and use `operate(operation="deliver")` with `group="bench"`. The [delivery example](../README.md#deliver-declared-files) gives the current request shape. Its `delivery.json` preserves the entry point, numerical environment, licenses and transition dependency. The component's declared call takes `request` and `controller`. Delivered Python calls can use a program's `init` and `step` functions directly.

```python
evaluate = bench(request)
report = evaluate(init, step)
verified = verify_program(request, init, step, report)
```

`bench` fixes the scenarios and constructs one discrete transition per plant. Call `evaluate` repeatedly while tuning. Each call reinitializes every scenario. `step` receives only the controller state, current time, reference and drive-side measurement. The bench scores the commands exactly as the program returns them and records evidence of any limit violation.

`verified` indicates agreement between independent integration and the report. Check `report["decision"]` for performance against the limits. Keep digests of both the program and the scenarios for local replay. Determinism, the sources of information used by the program and its applicability still require separate checks.

## Three uses of the same transition

The following three uses share the declared transition implementation. The explicit [held-sequence study](../studies/held-sequence/component.json) and the current [study acceptance driver](../../tools/accept_studies.py) exercise the checked sequence. Standalone numerical use begins with the actual `transition` delivery group.

The [rotor problem](transfer/problem.json) has unwrapped angle `p` in rad and speed `v` in rad/s. With current `i` in A and opposing load torque `d` in N m, its numerical equations in SI units are `p' = v` and `v' = 2 i - d - v`. For a held interval `h`, let `k = 1 - exp(-h)` and `r = 2 i - d`. The exact changes in speed and angle are `k (r - v)` and `k v + (h - k) r`. The named columns have different signs, gains and units.

1. Select `urn:noema:component:held-linear-transition` at an exact revision and supply `inputs.request` with the continuous model. The component constructs the matrix exponential. Its checker integrates each state and input basis separately. Inspect the returned `report`, check observations and actual events.
2. Export `group="transition"` through `operate(operation="deliver")` and use the implementation and checker as shown in [USAGE.md](held-linear-transition/USAGE.md). In the fixed screening experiment, the four candidate periods are 0.05, 0.1, 0.2 and 0.4 s. From rest, current is sampled as `i = (1 + 3 (1 - v))/2` for two seconds. The opposing load is 0.2 N m on `[0.8,1.2)` s. A trial passes if sampled absolute speed stays at or below 1.1 rad/s and departure from 1 rad/s stays at or below 0.05 rad/s from 0.8 s onward. The longest passing candidate is 0.2 s. The 0.4 s candidate reaches 1.319 rad/s and fails both tests. Each simulated boundary is compared with the rotor's closed-form solution. These numerical observations retain their finite-sample scope.
3. Select `urn:noema:study:held-sequence` with the model and six prescribed input pairs from [problem.json](transfer/problem.json). The definition explicitly calls the transition, then runs a [sequence propagator](transfer/propagate.py), a [recurrence check](transfer/check_sequence.py) and a [whole-trajectory check](transfer/check_joint.py). The last check integrates the original continuous equations directly, including the nonzero initial condition. Inspect the transition's own check and both downstream claims separately. The output contains seven state boundaries, units, hold, period and conditions, while the internal report remains private. The [joint implementation](transfer/joint.py) remains available for checking member coverage against the same internal result.

The study acceptance result stores the held-sequence run under `results.held` in `acceptance.json`. Use actual events and artifact digests when comparing independent, repeated and joint executions.

The period choice applies to the four tested candidates, the listed samples and the given load pulse. These experiments establish no continuous-time peak bound. The [transition tests](held-linear-transition/test_transition.py), [sequence tests](held-linear-transition/test_transfer.py) and [bench tests](motion-verify/test_replay.py) exercise unit and timing mismatches, swapped inputs, altered conditions, missing states and anticipatory commands.

## Replay

Run these commands from the component repository with the current core interpreter and the prepared runtime root. It must provide `env/mechanics/bin/python` for the numerical work, together with the profiles needed by the other declared studies.

```bash
../noema/.venv/bin/python -B tools/accept_studies.py "$PROJECT" "$LIBRARY" --runtime-root "$RUNTIME"
/usr/bin/python3 -I -S -B "$PROJECT/products/A/verify.py"
/usr/bin/python3 -I -S -B "$PROJECT/products/B/verify.py"
/usr/bin/python3 -I -S -B "$PROJECT/products/C/verify.py" incumbent
/usr/bin/python3 -I -S -B "$PROJECT/products/C/verify.py" rigid
/usr/bin/python3 -I -S -B "$PROJECT/products/C/verify.py"
```

The fixed numerical environment uses CPython 3.12.3, NumPy 2.5.5 and SciPy 1.18.1. Each stage's product directory can be moved independently. Deployment and verification require only the Python 3.12 standard library. `controller.py` exposes `state = init()` and `state, command = step(state, time_s, reference, measured_position)`.

Each product contains `model.json`, `design.json`, `controller.json`, `report.json`, `traces.json` and `independent.json`. The run records preserve the actual numerical environments and events. `acceptance.json` stores five motion results and their product replays under `results.motion`. Export a selected run through `export_bundle` when a portable evidence record is needed.

On the compliant stage, `incumbent` runs the [specified rigid controller](motion-transmission/incumbent.py) exactly as supplied. `rigid` runs the rigid rotary stage program generated in this study. Both face the same three scenarios. Each has an expected verdict of `fail` because the controller exceeds the limits. A successful independent replay still exits with code zero.

In the heavy-load scenario the specified controller produces about 43.54% overshoot and the rigid rotary stage program about 39.05%. With the four-state design, overshoot in that scenario falls to about 0.335% and the settling time is 0.43 seconds.
