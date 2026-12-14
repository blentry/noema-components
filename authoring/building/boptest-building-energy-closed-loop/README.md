# Closed-loop BOPTEST heat pump simulation with IFC floor areas and a clock fault

This offline study combines explicit IFC floor areas, heat pump feedback control and the BOPTEST FMI 2.0 building model. `request` specifies the IFC path, the settings for a one-day simulation and the time of fault injection. `policy` carries the implementation ID and source digest returned by the selected controller. The built-in qualification cases run for 86400 seconds in 900-second steps. Three independent scenarios use the same FMU and weather timeline. They cover baseline operation, feedback control and feedback with a clock fault.

The [proportional controller](../heat-pump-control-policy/README.md) and the [on/off controller](../heat-pump-threshold-policy/README.md) both supply a `HeatPumpFeedbackPolicy` that the loop evaluates at each step. Neither supplies a precomputed daily schedule. The loop verifies the entry point and digest against the [registry](resources/SOURCES.json). Every 900 seconds it passes the latest accepted room temperature and occupancy state to the selected code and sends the resulting BOPTEST control inputs to the FMU.

The baseline keeps the official initial control settings and makes 0 policy calls. Each of the other scenarios makes 96 calls. Starting at hour 10, the clock fault shifts temperature timestamps back by 900 seconds. The controller rejects samples older than 300 seconds and holds the last valid temperature. The model is reinitialized for each scenario so that no thermal state carries over.

The study assumes occupancy from hour 8 to hour 18 relative to the simulation start. Discomfort is the time integral of the amount by which operative temperature falls outside 20 to 26 °C during occupied hours, in K·h. Energy use integrates the electrical power of the compressor, outdoor fan and water circulation pump. It excludes domestic hot water and other building loads. Energy use per unit area uses the sum of the areas explicitly declared in the IFC file. The supplied IFC4 input declares two spaces of 48 m² and 144 m².

Each of the [two fixed cases](cases.json) binds a specific policy to its own reference values. The table shows local simulation replays. No field measurements are involved. Both fault scenarios reject 56 samples. Qualifying the proportional policy does not qualify the on/off policy.

| Controller | Baseline kWh | Feedback kWh | Feedback discomfort K·h | Clock fault kWh | Fault discomfort K·h |
|---|---:|---:|---:|---:|---:|
| Proportional | 75.519 | 31.355 | 20.069 | 35.780 | 17.227 |
| On/off | 75.519 | 38.016 | 12.846 | 38.922 | 12.846 |

The published workflow calls `ifc-space-inventory` to extract the areas. In a standalone run, `run.py` in the delivery directory reads the bundled IFC file directly. `delivery/loop` includes both candidate controllers and their licenses, the FMU and the Fortran library. Prepare the Python environment separately using the [offline instructions](../../../docs/qualification/offline.md).

The [acceptance script](../../core/python-offline-product/README.md) selects two control paths for the same goal and reruns qualification for each. It then stops MCP, loads the delivered files independently and compares the complete histories of temperature, power, commands and integrated quantities. Check `used_policy` and each scenario's `policy_calls` to see which implementation actually ran.
