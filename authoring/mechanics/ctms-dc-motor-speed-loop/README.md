# Closed-loop PID speed control for the CTMS DC motor

## Run the model

Import `run.py` from this directory in a Python 3.12.3 environment with NumPy 2.5.5 and SciPy 1.18.1. Call `run({"request": request}, parameters)` and read `result` from the returned object. Use `check(outputs, parameters)` for an independent calculation and `oracle.check(outputs, parameters)` to compare against the external case reference.

The request can set `J`, `b`, `K`, `R` and `L` under `plant`, and `Kp`, `Ki` and `Kd` under `pid`. It can also set `setpoint_rad_s`, `stop_time_s` and `report_step_s`. The defaults match the CTMS Motor Speed example. Speed is in rad/s and time in s. The model treats voltage as an ideal control input without saturation.

## References and licenses

The motor parameters and speed loop structure follow the Motor Speed System Modeling and Control PID pages of the University of Michigan's *Control Tutorials for MATLAB and Simulink*. The reference values in `component.json` come from an independent numerical calculation of the step response of the closed-loop transfer function.

The component bundles no external binaries or data. NumPy and SciPy both use the BSD 3-Clause license. Tests ran with CPython 3.12.3, NumPy 2.5.5 and SciPy 1.18.1.

The model omits voltage saturation, current limits, nonlinear friction and sensor dynamics. Results cover only the requested simulation interval.
