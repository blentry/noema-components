# Energy, environment and geographic information

Each component pins the PGLib networks, MODFLOW inputs or Natural Earth spatial data it uses. The workflows run in the opf, grid and gis environments or use native solvers. See the [qualification criteria](../../docs/qualification/basis.md) for versions, reference quantities and coverage.

## Reproduce the results

Follow the [offline instructions](../../docs/qualification/offline.md). `results/earth/` contains the deliverables and evidence for each case in this group. `products/france.gpkg` is the GeoPackage reconstructed by digest from the projection result. `regressions/` records the independent tests.

## Power flow conventions and units

Battery active power is positive when the battery discharges into the AC bus. Both the inverter and the pandapower static generator take active and reactive power injections into the grid as positive. At the network interface the component converts kW and kvar to MW and Mvar and checks each scheduled value against the network input. Reversing either sign must trigger rejection even if the modified network still satisfies its own power balance.

## Comparing electricity bills with and without storage

To determine how much storage saves on electricity, use the **sending-end meter**. The dispatch objective alone cannot answer this question. Sending-end `grid_p_mw` includes line losses. Positive values denote purchases and negative values denote sales.

Request only `StorageGridCostComparison` in the first question. Take the inputs from the [combined operation cases](storage-inverter-grid/cases.json). `request` supplies `StorageEquipmentAndControl`, `inputs.feeder` supplies `StorageFeederWindow`, and `inputs.dispatch_prices` supplies `StorageDispatchPrices`. All concepts have the prefix `urn:noema:concept:`.

- `storage-inverter-grid` derives net demand for each dispatch interval from feeder loads. It exposes the actual controlled trajectory and the default settlement tariff. Dispatch prices serve as settlement prices by default. An explicit `GridIntervalEnergyTariff` takes precedence, including a fixed value inherited from an earlier question.
- `storage-disabled-baseline` uses the same feeder and actual loads, sets both active and reactive storage power to zero and runs an independent AC power flow. It checks the result using the high-voltage root of the two-bus equation for squared voltage. See the [line equation](storage-inverter-grid/README.md).
- `storage-economic-comparison` takes `active`, `baseline` and a tariff table in `request`. The network, loads, connection point and interval boundaries must match. Each interval costs `grid_p_mw × 1000 × interval_seconds / 3600 × unit_price`. Negative power uses the selling price. Savings equal the baseline bill minus the controlled bill. This difference alone does not establish project profitability. The operating verdict remains separate.
- `storage-cost-ceiling` independently recalculates the bill from the two meter trajectories and the rates. It checks whether the unrounded actual net cost is at most `StorageCostCeiling.max_active_cost`. Equality passes. Exceeding the budget gives a supported negative verdict and counts as a completed evaluation.

In `half-hour-delay-capability-energy-guard`, the planned cost is -12.5. With a one-step delay, clipping and line losses, the actual cost is about 124.501595. The baseline costs about 60.500208, so storage adds about 64.001387 to the bill.

For successive revisions, use a new `request` each time and set `base` in `advance` to the preceding receipt. Supply only the new conditions in the table through `change`. When adding the budget check, also specify `decide`, the adopted method revision and the reason for adopting it.

| Change | New conditions | Run | Reuse |
| --- | --- | --- | --- |
| Change settlement prices | Buy `[100,1,1]`, sell `[80,0,0]` | Comparison | Both trajectories |
| Redispatch | Dispatch buy prices `[90,2,2]`, sell prices `[75,0,0]` | Combined operation and comparison | Storage-disabled baseline |
| Change the load | Feeder active power `[0.002,0.001,0.001]` MW | Both trajectories and comparison | No previous trajectory |
| Add a criterion | Budget 102, check whether the bill stays within the limit | Budget check | Previous bill |

The baseline costs about 51.000175 in both of the first two revisions. The corresponding actual costs are about 51.250188 and 51.000186. The second dispatch deliberately uses buying and selling prices that differ from the settlement prices. The battery no longer shifts active energy between intervals, but the delayed reactive power command still affects line losses. Changes to load, topology or time intervals invalidate the previous baseline.

From the component repository root run `../noema/.venv/bin/python -B tools/campaign/natural_studies.py "$project" "$library"`. Use a new project, a library that already contains the admitted components and a `NOEMA_RUNTIME` with `grid` available. The script does not publish components. It saves each goal, proposal, plan and execution under `natural/` and summarizes them in `natural.json`. The same script also checks [instrument replay over a different time window](../integration/scientific-instrument/README.md).
