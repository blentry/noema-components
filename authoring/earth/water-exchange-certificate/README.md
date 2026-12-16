# Water exchange certificate for an unknown second-day price

Let `S` denote the initial water stock, `d1,d2` the two daily demands, and `a,c` the unit costs of first-day purchases and reservoir water, respectively. The continuous model assumes `0<S<=min(d1,d2)`, nonnegative prices, enough external supply to meet all demand on either day and no other changes in water volume. For daily withdrawals `(x,y)`, meeting demand requires purchases of `(d1-x,d2-y)`. The withdrawals must also satisfy `x>=0,y>=0,x+y<=S` and respect any first-day receipt.

Every feasible point is a convex combination of `(0,0),(S,0),(0,S)` with weights `1-(x+y)/S,x/S,y/S`. Cost is affine, so comparing the vertices covers the entire feasible region without requiring integer volumes. Once the first-day withdrawal `h` has occurred, the feasible set shrinks to the line segment between `(h,0)` and `(h,S-h)`. If `h=S`, only one point remains.

The [generator](run.py) writes each vertex cost as `intercept + slope*p`. For each vertex it finds the nonnegative prices at which the candidate costs no more than that vertex, then intersects those price sets. `optimal_prices: null` means the intersection is empty. An interval with `upper: null` has no finite upper bound.

The [checker](check.py) independently compares marginal savings per unit. Leaving water unused saves 0, withdrawing it on day one saves `a-c`, and withdrawing it on day two saves `p-c`. Every option assigned a positive volume must attain the highest available saving. Once day one is complete, the remaining choices are to retain the water or withdraw it on day two.

For a schedule that reserves all water for day two, the initial condition is `p>=max(a,c)`. After all first-day demand has been purchased, the condition becomes `p>=c`. This derivation gives the thresholds 3 and 1 in the [fixed cases](component.json). `tests/test_exchange.py` also varies initial stock, first-day price and remaining volume, and covers partial actions and unequal demands.

The `WaterExchangeCertificate` binds the complete facts and schedule. It records actual deliveries, remaining stock, cost coefficients, comparison vertices and the conditions under which the result holds. It applies only to that situation and leaves the actual price unresolved. See the [interval check](../water-price-proof/) and [full example](../water-horizon-model/).
