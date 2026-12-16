# Battery storage, inverter and AC feeder

Starting from a dispatch schedule, the study checks whether the power actually delivered to the grid stays within equipment and network limits after clipping, delays and protective actions. Of the four fixed cases, normal operation and delayed operation with clipping pass. Sensor failure and overtemperature both trigger a lockout and a rejected operating verdict.

## Connecting the components in Noema

Select a fixed case from `component.json` and use `supplied = case["inputs"]`. The `request` contains battery, inverter, fault, control and thermal parameters. The `feeder` input contains only `network`, `storage_bus` and `clock_s`, so the baseline with storage disabled can use it independently. `dispatch_prices` provides the timeline and the buying and selling prices for dispatch. These are independent of any separately supplied settlement prices. The definition declares each upstream `call` and its input bindings.

Each adapter accepts `(inputs, parameters)` and returns `{"request": ...}` for the next component. Place the contents of each upstream `result` directly under the key shown below.

| Adapter | Component called separately | Result key |
| --- | --- | --- |
| `prepare.battery` | `battery-dispatch` | `dispatch` |
| `prepare.inverter` | `inverter-capability-limit` | `inverter` |
| `prepare.network` | `ac-grid-storage-power-flow` | `network` |

`run.run(inputs, {})` takes these three results and the original request and returns `{"result": ...}`. The inverter gives active power priority by default. Each upstream result remains available separately. `dispatch.soc_kwh` describes the scheduled state of charge. The top-level `soc_kwh` follows the actual injection. Each boolean in `operating_window` covers one interval. `limits` summarizes the constraints, and `status` also requires the final stored energy to meet its target.

## Model and operating criteria

- Positive P means discharge. Positive Q means reactive power injected into the bus. The power flow component receives kW and kvar and converts them to MW and Mvar. The feeder consists of a slack bus, a PQ bus at the same voltage level and a series line without shunt branches. The PQ bus hosts both the loads and storage. Dispatch sums the active power of the loads at each step to derive net demand. A positive sum counts as load and the magnitude of a negative sum counts as generation. There is no separate copy of the dispatch load.
- The control sampling period is `interval_hours × 3600` seconds. The output starts at zero during the delay and then follows the clipped command from `delay_steps` earlier. Available stored energy further limits active power. A `sensor_loss`, an `inverter_trip` or a temperature at or above `max_c` at the start of a step shuts off P and Q for that step and latches the lockout for the rest of the simulation. If the temperature first reaches the limit at the end of an interval, that interval already violates the limit. Lockout starts at the next step.
- The single-node thermal model treats all battery charge and discharge losses as heat and ignores additional losses from reactive power. For an interval of h hours, the rate of change of stored energy is `-P × η_charge` while charging and `-P / η_discharge` while discharging. Heat generation is `-P - rate_of_change_of_stored_energy`. Ambient temperature and losses stay constant within the step. The steady-state temperature is `T∞ = T_ambient + R × heat_generation`. The temperature at the end of the step is `T∞ + (T_start - T∞) × exp(-h / (RC))`. R is in K/kW and C in kWh/K. The synthetic scenarios supply the thresholds and thermal parameters.
- `check.check({**supplied, "result": result}, {})` independently checks dispatch feasibility, clipping, signs, control, thermal state, power balance at both ends and the verdict. Line loading may reach 100% of rated current. The buses supply the voltage limits. A successful check establishes that the evidence supports the verdict. Read `result.status` for permission to operate in the model. Field protection settings and safety certification require independent validation.

## Fixed references and tests

The case's `checker` driver fixes the independent oracle, reference, inputs, scope and tolerances. Use the [qualification operation](../../README.md#qualify-a-fixed-component) to execute that driver with the returned report. The two-bus reference uses the high-voltage root for squared receiving-end voltage u in `u² + (2(rP+xQ) - V_send²)u + (r²+x²)(P²+Q²) = 0`. P and Q are the net loads after subtracting the storage injection, in MW and Mvar. Voltage is in kV and impedance in Ω. The line current is `sqrt((P²+Q²)/(3u))` kA. The fixed references retain the analytical values. The line loading comparison allows a relative error of 5×10⁻⁶ at low loads.

Run the commands in this directory with Python 3.12 and the packages in `requirements-test.txt` installed. The tests call all three upstream components directly. They reverse active and reactive power separately and solve the power flow again. Mutation tests cover the clock, control, temperature, stored energy and conclusions.

```sh
python -m unittest discover -s tests -v
python tests/run_integration.py
```

The second command replays the original two-interval case in `tests/fixture.json`. It writes the run record to `tests/storage-inverter-grid-integration.json` by default. Set `EARTH_EVIDENCE_DIR` to choose a different directory.
