# Sampled position control and standalone controllers

These studies cover simulations only. Each stage uses one fixed controller across the specified finite set of scenarios. The plant and controller states start at zero. At each sample the controller receives only the current time, current reference, drive-side position and its own internal state. Only the test bench has access to the disturbance, actual inertia, true load-side state and future trajectory.

## From physical inputs to a controller

| Stage | Engineering input concept | State order | Applied loads and units |
| --- | --- | --- | --- |
| [Linear stage](motion-linear/cases.json) | `LinearPositionTable` | Displacement, velocity | Both the drive force and the disturbance pulse act on the carriage. Force is in N and displacement in m. |
| [Rigid rotary stage](motion-rotary/cases.json) | `RigidRotaryStage` | Angle, angular velocity | Both torques act on the rotor. Torque is in N m and angle in rad. |
| [Compliant rotary stage](motion-transmission/cases.json) | `CompliantRotaryStage` | Drive angle, drive angular velocity, load angle, load angular velocity | The command torque acts on the drive side and the disturbance torque on the load side. Both use the same positive direction. |

All concepts use the prefix `urn:noema:concept:`. Supply the `request` from the relevant case and ask for a `MotionVerificationReport`. [motion_study.py](../../tools/motion_study.py) shows the full calls, including the requested verdicts. Each of the three dynamics models supplies two separate projections.

- `MotionDesignRequest` contains the nominal model, sample period, actuator limit and design weights. It excludes the scenario array.
- `MotionBench` contains the sample period, step count, actuator bounds, scoring thresholds and a model for each scenario. Supply a `MotionController` alongside it to test an existing control law directly.

The plant follows `dx/dt = A x + b u + e d`, where `u` is the applied command and `d` is a separately injected pulse. The row vector `sense` multiplies the state to produce the sole sensor reading. The row vector `load` gives the position used for scoring. On the compliant stage, the shaft transmits a torque of `k (theta_m - theta_l) + c (omega_m - omega_l)`. The model subtracts it from the drive side and adds it to the load side. Angles are unwrapped. The model assumes direct transmission with no gearing, backlash or dry friction.

## Design and verification

The [general design procedure](motion-design/run.py) discretizes the nominal model under a zero-order hold to obtain `F, G`. For a constant position reference, the equilibrium solution at unit load position supplies the feedforward term. The discrete LQR uses a state penalty of `diag(q)` and a command penalty normalized to 1. A dual Riccati equation gives the prediction covariance and the gain for correcting the estimate with the current position measurement. `diag(w)` provides tuning weights relative to unit sensor variance. The specified scenarios use exact position samples. The design procedure solves Riccati equations. The checker uses closed-loop matrix identities and also tests the control law on every basis vector.

The controller input vector `v` is `[reference, measured_position]`. Its state `z` starts at zero. The controller computes `u = clip(C z + D v, -limit, limit)` and returns `z_next = A z + B v` and `u`. The predictor uses the linear command before clipping. The plant receives the clipped command. This design includes neither anti-windup nor actuator dynamics. The nominal closed-loop poles apply only to the unsaturated linear model. Changes to the period, units, measurement conditions or scenarios require fresh verification.

The linear stage uses `q=[160000,784]` and the rigid rotary stage uses `q=[196,0.64]`. Both set the observer process weights for position and velocity to `[0.0001,10000]`. On the compliant stage, `q=[0,0.25,36,0.36]` gives zero direct penalty to the drive angle and assigns costs to the load angle and both velocities. Both state pairs use the same observer weights as above. Trial runs with the public nominal models and limits led to these fixed candidate values. Their optimality remains unproven.

The [closed-loop replay](motion-verify/run.py) advances the state one sample at a time using the discretized matrices. The [independent implementation](motion-verify/check.py) uses a standard-library RK4 integrator to integrate the continuous dynamics for each basis vector in 32 substeps per sample. It independently constructs the transition and recomputes every command, load trajectory and metric. Comparisons use an absolute tolerance of `2e-9` and a relative tolerance of `2e-8`. Verdicts must match exactly. Product verification also runs the deployed `controller.py`.

Scoring includes time zero and the final boundary. The command is sampled at the left endpoint of each interval and held for one sample period. Disturbance intervals include the left endpoint and exclude the right. For a signed reference `r` and load position `y`, the overshoot ratio is `max(0,max(y/r-1))`. Settling time is the first sample time from which the relative error stays within the 2% band. It is `null` if the response never settles. Steady-state error is the largest absolute relative error over the final 0.2 seconds, including both endpoints. All metric limits are inclusive.

The verdict for `urn:noema:relation:meets-position-limits` covers only the fixed controller and the listed tests. It excludes peaks between samples, continuous parameter ranges and physical hardware performance.

## Test an existing controller program

Fixed matrices may not represent a controller exactly if it shapes the reference over time or updates its state with the clipped command. Revision `6.0.1` of `motion-verify` provides the [bench delivery group](motion-verify/USAGE.md). Use `discover` to obtain the implementation IRI and `deliver` to materialize the code and scenario structure locally. Within the graph, `run` still takes a `MotionBench` and a `MotionController`. Local calls can use the controller's `init` and `step` functions directly.

```python
evaluate = bench(request)
report = evaluate(init, step)
verified = verify_program(request, init, step, report)
```

`bench` fixes the scenarios and constructs one discrete transition per plant. Call `evaluate` repeatedly while tuning. Each call reinitializes every scenario. `step` receives only the controller state, current time, reference and drive-side measurement. The bench scores the commands exactly as the program returns them and records evidence of any limit violation.

`verified` indicates agreement between independent integration and the report. Check `report["decision"]` for performance against the limits. Keep digests of both the program and the scenarios for local replay. Determinism, the sources of information used by the program and its applicability still require separate checks.

## Replay

Run these commands from the component repository with an interpreter containing the core for this release and a `NOEMA_RUNTIME` that provides the `mechanics` environment. Use an empty project and a library containing the admitted revisions.

```bash
../noema/.venv/bin/python -B tools/motion_study.py "$PROJECT" "$LIBRARY"
/usr/bin/python3 -I -S -B "$PROJECT/A/product/verify.py"
/usr/bin/python3 -I -S -B "$PROJECT/B/product/verify.py"
/usr/bin/python3 -I -S -B "$PROJECT/C/product/verify.py" incumbent
/usr/bin/python3 -I -S -B "$PROJECT/C/product/verify.py" rigid
/usr/bin/python3 -I -S -B "$PROJECT/C/product/verify.py"
```

Design and simulation use CPython 3.12.3, NumPy 2.5.5 and SciPy 1.18.1. Each stage's `product` directory can be moved independently. Deployment and verification require only the Python 3.12 standard library. `controller.py` exposes `state = init()` and `state, command = step(state, time_s, reference, measured_position)`.

`model.json`, `design.json`, `controller.json`, `environment.json`, `report.json`, `traces.json` and `independent.json` record the specific model and units, fixed parameters, environment, raw samples and verification results. `motion.json` summarizes the five project receipts. `motion/<question-name>/evidence` holds each question's exported bundle.

On the compliant stage, `incumbent` runs the [specified rigid controller](motion-transmission/incumbent.py) exactly as supplied. `rigid` runs the rigid rotary stage program generated in this study. Both face the same three scenarios. Each has an expected verdict of `fail` because the controller exceeds the limits. A successful independent replay still exits with code zero.

In the heavy-load scenario the specified controller produces about 43.54% overshoot and the rigid rotary stage program about 39.05%. With the four-state design, overshoot in that scenario falls to about 0.335% and the settling time is 0.43 seconds.
