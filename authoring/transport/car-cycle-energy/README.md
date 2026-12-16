# Wheel and battery energy over a driving cycle

## Using the component

The `request` input port follows the request structure in [component.json](component.json). The cycle is fixed at `EPA_UDDS_1Hz` and runs offline. Vehicle inputs include actual mass, rolling resistance coefficient, aerodynamic drag area, air density, drive efficiency, regenerative efficiency, maximum driving force and power at the wheels, maximum regenerative power and maximum braking force. Equivalent rotating mass and accessory power default to zero. Enter grade as a fraction, for example `0.01` for 1%. All other quantities use SI units.

`prepare.py` extracts the two vehicle masses. The definition's `call-balance` step explicitly calls the pinned [longitudinal model](../longitudinal-balance/README.md) and binds its `/report/value` to `balance` on the `solve` step. It retains the original request as `request`. The Python driver declares the exact `longitudinal-balance/resources/balance.py` bytes as a staged resource. For a direct local call, see `_solve` in [test_component.py](test_component.py).

The component assumes speed changes linearly between adjacent one-second EPA samples and computes average speed, acceleration and distance for each interval. It passes the sum of rolling resistance and aerodynamic drag to the shared model and uses `sin(atan(grade))` for the grade projection. Equivalent rotating mass contributes only to inertia. It adds neither rolling resistance nor gravitational force on a grade.

Given acceleration, the model computes wheel force, signed work and positive work over each interval. Summing positive work and dividing by drive efficiency gives the battery energy required for traction. Regenerative efficiency and power limits reduce the energy recovered from negative work. Accessory energy is the time integral of accessory power. When the vehicle cannot follow the target cycle, the component still estimates the energy required by the ideal target trajectory and identifies the violated constraints.

The result does not represent an EPA energy consumption label. The model excludes temperature and battery state, variations in tire and aerodynamic characteristics with speed and environment, gear changes, tire slip, thermal management dynamics, charging losses, changes in passenger load and measurement error. Use parameters from the vehicle under study or explicitly identify them as analysis assumptions.

## Public materials and pinned digests

- `resources/uddscol.txt` is the EPA UDDS table of elapsed time and target speed at one-second intervals. It comes from the EPA dynamometer drive schedules page and its `uddscol.txt` file.
- The file has SHA-256 `cc9f3edf2f0626976a6552d9f5c88867e1805ed3f321df9ec943a3e0353687b6`. Both the entry point and the oracle enforce this digest. The table contains 1370 samples from 0 through 1369 s. The original speeds are in mph.
- The emissions test cycle data was downloaded directly from the EPA's federal website. The EPA page gives no separate license for this text file. Works prepared by federal employees as part of their official duties generally fall outside US copyright protection under 17 U.S.C. §105, but the EPA site also hosts material created by others. The recorded status is therefore “federal government data source, no file-level license statement on the page.” Reuse retains the source attribution and pins the file by digest.
- The NREL FASTSim technical user guide provides background on driving-cycle energy simulation. This component implements its own model and makes no claim that its qualification results match FASTSim or EPA vehicle measurements.
- The component authors' code uses the MIT License. It runs with the Python 3.10+ standard library and has no third-party Python dependencies.

The current definition declares `resources/uddscol.txt` in the Python drivers' staged resources and pins its bytes in the component revision. Keep the declared paths and source attribution with any delivered or independently executed copy. Use the [current qualification commands](../../README.md#qualify-a-fixed-component) for an exact revision.
