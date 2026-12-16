# Energy, environment and geographic information

Each component pins the PGLib networks, MODFLOW inputs or Natural Earth spatial data it uses. The workflows run in the opf, grid and gis environments or use native solvers. See the [qualification criteria](../../docs/qualification/basis.md) for versions, reference quantities and coverage.

## Reproduce the results

Follow the [runtime instructions](../../docs/qualification/offline.md) and the [current authoring commands](../README.md). Fixed-case results identify the selected revision, run and artifacts. The geographic projection can produce a GeoPackage reconstructed from its recorded bytes and digest. Check the actual output path and receipt for that run.

## Power flow conventions and units

Battery active power is positive when the battery discharges into the AC bus. Both the inverter and the pandapower static generator take active and reactive power injections into the grid as positive. At the network interface the component converts kW and kvar to MW and Mvar and checks each scheduled value against the network input. Reversing either sign must trigger rejection even if the modified network still satisfies its own power balance.

## Comparing electricity bills with and without storage

To determine how much storage saves on electricity, use the **sending-end meter**. The dispatch objective alone cannot answer this question. Sending-end `grid_p_mw` includes line losses. Positive values denote purchases and negative values denote sales.

Select [storage-comparison](../studies/storage-comparison/component.json) as the explicit root. Its inputs are `equipment`, `feeder` and `dispatch_prices`, with optional `settlement` and `ceiling`. Take the first three values from a [combined operation case](storage-inverter-grid/component.json) at `cases[].inputs.request`, `cases[].inputs.feeder` and `cases[].inputs.dispatch_prices`, respectively. The study declares its calls and returns `bill`, both trajectories and the optional budget report.

- `storage-inverter-grid` derives net demand for each dispatch interval from feeder loads. It exposes the actual controlled trajectory and the default settlement tariff. The study uses dispatch prices for settlement when its optional `settlement` input is absent. A supplied settlement tariff is retained across revisions until explicitly changed.
- `storage-disabled-baseline` uses the same feeder and actual loads, sets both active and reactive storage power to zero and runs an independent AC power flow. It checks the result using the high-voltage root of the two-bus equation for squared voltage. See the [line equation](storage-inverter-grid/README.md).
- `storage-economic-comparison` takes `active`, `baseline` and a tariff table in `request`. The network, loads, connection point and interval boundaries must match. Each interval costs `grid_p_mw × 1000 × interval_seconds / 3600 × unit_price`. Negative power uses the selling price. Savings equal the baseline bill minus the controlled bill. This difference alone does not establish project profitability. The operating verdict remains separate.
- `storage-cost-ceiling` independently recalculates the bill from the two meter trajectories and the rates. It checks whether the unrounded actual net cost is at most `StorageCostCeiling.max_active_cost`. Equality passes. Exceeding the budget gives a supported negative verdict and counts as a completed evaluation.

In `half-hour-delay-capability-energy-guard`, the planned cost is -12.5. With a one-step delay, clipping and line losses, the actual cost is about 124.501595. The baseline costs about 60.500208, so storage adds about 64.001387 to the bill.

For successive revisions, use a new `request` each time, set `action="revise"` and identify the preceding run with `run` or `base`. Supply changed inputs through `change`. The study's declared budget branch runs when `ceiling` is supplied. No new process needs to be inferred from the requested report.

| Change | New conditions | Run | Reuse |
| --- | --- | --- | --- |
| Change settlement prices | Buy `[100,1,1]`, sell `[80,0,0]` | Comparison | Both trajectories |
| Redispatch | Dispatch buy prices `[90,2,2]`, sell prices `[75,0,0]` | Combined operation and comparison | Storage-disabled baseline |
| Change the load | Feeder active power `[0.002,0.001,0.001]` MW | Both trajectories and comparison | No previous trajectory |
| Add a criterion | Budget 102, check whether the bill stays within the limit | Budget check | Previous bill |

The baseline costs about 51.000175 in both of the first two revisions. The corresponding actual costs are about 51.250188 and 51.000186. The second dispatch deliberately uses buying and selling prices that differ from the settlement prices. The battery no longer shifts active energy between intervals, but the delayed reactive power command still affects line losses. Changes to load, topology or time intervals invalidate the previous baseline.

From the component repository root, run the [study acceptance driver](../../tools/accept_studies.py) with the prepared runtime profiles.

```bash
../noema/.venv/bin/python -B tools/accept_studies.py "$PROJECT" "$LIBRARY" --runtime-root "$RUNTIME"
```

`acceptance.json` records the storage sequence's scientific call counts of 3/1/2/3/1, actual run results and costs. The same driver checks [instrument replay over a different window](../integration/scientific-instrument/README.md), factory optimization and the water, held-sequence and motion studies. Its checks inspect actual reused events and changed inputs.
