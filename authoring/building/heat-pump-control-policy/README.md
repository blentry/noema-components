# Heat pump temperature feedback policy

Call `run(inputs, parameters)` with `request` as the sole input key. The following request body supplies two temperature predictions.

```json
{
  "samples": [
    {"time_s": 0, "predicted_zone_temperature_c": 18.0, "occupied": true},
    {"time_s": 1800, "predicted_zone_temperature_c": 20.2, "occupied": true}
  ]
}
```

The defaults are an occupied setpoint of 20 °C, an unoccupied setback of 17 °C, a deadband of 0.3 °C and a proportional gain of 0.5 per °C. Override them in the second argument. The first prediction must be at 0 seconds relative to the simulation start. Subsequent times must increase strictly.

The return value has the form `{"result": {"controller": ..., "schedule": [...], "units": ..., "policy": ...}}`. Pass the entire `result` object to `strategy_result` in the simulation request. This policy implements a simple proportional temperature rule. The caller supplies predicted room temperatures. The policy has no built-in building state estimator.

A separate output, `policy`, projects `report.value.policy` and gives the exact implementation ID and digest of the default policy. It excludes custom parameter overrides. The [closed loop](../boptest-building-energy-closed-loop/README.md) can evaluate this policy at each step or use the [on/off controller](../heat-pump-threshold-policy/README.md). Use `operate(operation="deliver")` with the selected component reference and `group="policy"` to export the matching entry point, environment and license. Inspect `delivery.json` and follow the [current delivery example](../../README.md#deliver-declared-files). The fixed modulation, saturation and deadband cases qualify only the proportional policy.
