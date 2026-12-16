# Which day should use the reservoir water?

Demand is 10 m³ on each of two days. The reservoir holds 10 m³ in total. Reservoir water costs 1 per unit, outside purchases cost 3 per unit on day one and `p` on day two. The original schedule buys all the water on day one and draws all the water from the reservoir on day two. Its total cost is always 40. The two workflows below let you find a new schedule or assess the original one.

## Find a new schedule

`TwoDayWaterFacts` supplies demand, initial stock, the unit cost of reservoir water, the first-day purchase price and any first-day actions already taken. `SecondDayWaterTariff` supplies `unit_cost`. The concept prefix is `urn:noema:concept:`. See the [fixed inputs](component.json).

1. `water-horizon-model` represents the two days as demand nodes of equal priority. They share one reservoir source and each has a separate purchase channel. If day one is complete, the two first-day supply limits are fixed at the recorded volumes, which sum to first-day demand. An explicit `call` invokes [priority-based allocation](../water-allocation-plan/) to meet demand first and then minimize cost.
2. Divide each day's reservoir withdrawal by 86400 and pass the rates in m³/s to the two 24 h intervals of the [reservoir balance](../reservoir-water-balance/). `storage_m3` reports initial stock and the stock at the end of each day. The model assumes no inflow, rainfall, evaporation, other withdrawals or residual value of stored water. Including any of these effects requires changes to the model.
3. The [shared modeling code](../finite-linear-solve/) also generates a `FiniteLinearProgram` with constraints `r1+b1=d1`, `r2+b2=d2` and `r1+r2<=S`. Withdrawals and purchases are nonnegative. The first-day variables have equal lower and upper bounds for actions already taken. The objective is `c*(r1+r2)+a*b1+p*b2` in a single currency. Explicit calls to `finite-linear-solve` and the [independent verifier](../finite-linear-proof/) can then supply a candidate and check feasibility, stated cost and the lower bound separately against the original model. Constraints use m³ and unit prices use currency/m³. The exact checks apply to the finite model with inputs interpreted as decimals. They provide no hydrological forecast.

If only a price interval is available, its midpoint cannot stand in for the actual second-day price. Use the fixed-schedule assessment below.

## Assess the original schedule

The [water exchange certificate](../water-exchange-certificate/) uses only the fixed facts and `TwoDayWaterSchedule`. It needs no second-day price. It reports daily supply volumes and feasibility separately, lists all potentially optimal vertices with their affine costs and derives the set of prices that make the original schedule optimal. The [price check](../water-price-proof/) then needs only the same facts, schedule and certificate plus a new `SecondDayWaterPriceRange`. It checks the stated cost, optimality for every price in the range and optimality at the actual price.

| Second-day unit price | Is the original schedule optimal? | Reason |
| --- | --- | --- |
| 8 or 5 | Yes | The original costs 40. Using all reservoir water on day one costs 90 or 60, respectively. |
| 3 | Yes, with ties | Both extreme allocations cost 40. So does every split that exhausts the stock. |
| 2 | No | Using all reservoir water on day one and buying everything on day two costs only 30. The original schedule still meets demand, is feasible and costs 40. |
| `[4,7]` | Yes | The entire interval lies in the set of prices at which the original schedule is optimal. |
| `[2,5]` | Optimality fails at some prices and remains unknown at the actual price | `p=2` disproves the universal claim. The actual price could fall on either side of the threshold. |
| 2 after buying all first-day demand | Yes | Day one has already cost 30. Drawing the remaining 10 m³ from the reservoir is cheaper than buying it and brings the total to 40. |

`executed_first_day` records the two measured first-day volumes and a nonempty `receipt`. It does not instruct the program to purchase water. The analysis script treats this record as a known fact in the simulation and does not authenticate the receipt externally. Changing the fact invalidates the previous certificate even if the numbers happen to match.

## Explicit Study and a Price Answer

Select [water-study](../../studies/water-study/component.json) and supply `facts`, `schedule` and `interval`. The definition declares the certificate and interval-check calls. For `[2,5]`, it pauses at a typed question about the actual price threshold. Resume the same run using the returned question ID, an observation value, `source`, `basis` and `conditions`. Caller-supplied price quotes retain their unverified conditions. They do not authenticate a market observation.

The [study acceptance driver](../../../tools/accept_studies.py) runs this branch and answers it with a quote of 4 currency/m³. The actual-price conclusion becomes `pass` with `evidence_verdict="conditional"`. The universal interval conclusion remains `fail`, and the cost check remains `pass`. The resume performs no new scientific solve. Follow the [current authoring commands](../../README.md) and inspect `results.water` in `acceptance.json`.

Changing first-day facts requires recomputing the certificate. A candidate with no multipliers may still be feasible and have a consistent bill, while its lower bound and optimality remain unknown. Integer rounding applies only after a separate integrality check. The [proof component's cases](../finite-linear-proof/component.json) retain these counterexamples.

A finding that the original schedule is suboptimal can fully answer its scoped question. Inspect actual run `judgments`, pending `questions`, source conditions and `acceptance` separately from process completion.
