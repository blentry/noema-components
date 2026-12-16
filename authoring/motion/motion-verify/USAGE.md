# Sampled position control

Select the exact revision of `urn:noema:component:motion-verify`, then use `operate` with `operation="deliver"` and `arguments={"component":ref,"group":"bench","destination":destination}`. Configure the project's library first. The resulting `delivery.json` identifies the entry point, environment, licenses and dependency files. Keep the delivered `held-linear-transition` directory alongside `motion-verify`. Use a `MotionBench` document matching `motion-verify/schemas/bench.json` in that delivery. The object contains `dt_s`, `steps`, `limit`, `limits` and `cases`. The continuous model is `dx/dt = A x + b u + e d`. `sense` maps the state to a drive position, `load` to a scored position. Each case has a nonzero signed reference and a half-open pulse `[first_tick, end_tick, amplitude]`.

```python
import json
from pathlib import Path
from runpy import run_path

folder = Path("motion-verify")
request = json.loads(Path("bench.json").read_text())
evaluate = run_path(str(folder / "run.py"))["bench"](request)
verify = run_path(str(folder / "check.py"))["verify_program"]
program = run_path("controller.py")
init, step = program["init"], program["step"]
result = evaluate(init, step)
if not verify(request, init, step, result):
    raise ValueError("Independent replay disagrees")
print(result["decision"], result["metrics"])
```

Prepare `evaluate` once for a fixed bench. Each call resets the plant and calls `init()` separately for every case. `step(state, time_s, reference, measured_position)` returns `(next_state, applied_command)`. Clip in the controller when appropriate. The bench records the issued command and treats excessive magnitude as a failed performance test. Use only deterministic simulation programs. No case identity, hidden state or disturbance is passed to `step`.

The report includes `traces[case_id].load` at all boundaries and `traces[case_id].command` for all intervals. Scores cover overshoot, permanent entry into the 2% band, maximum relative error over the last 0.2 seconds and absolute command peak. The checker independently integrates the continuous model with RK4 and repeats the program. A faithful report of a failed test also verifies. Keep the program, timing, bench, dependencies and trace with any claim. These checks cover only the finite samples supplied.
