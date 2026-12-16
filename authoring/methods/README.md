# Explicit Mathematical Methods

These are ordinary `noema.component/1` components, selected explicitly and run by
Python drivers. Each has a separate checker, three fixed qualification cases,
and a public report output bound to the driver's `result` field. Their calculations
and checkers use only Python's standard library.

| Component Directory | Computation |
| --- | --- |
| `integer-affine/` | Exact affine source grammar, full closed interval image, contract bounds and witness |
| `measurement-guard-band/` | Exact closed-interval guard band, declared coordinate/acquisition/calibration matches |
| `finite-population/` | Exact least-favourable-null hypergeometric tail, fixed population and planned sample |

The required `report-integrity` claim verifies the report calculation. It does
not assert that a reported scientific decision passes. A correctly computed
failure or unknown report can pass qualification. Consumers must read the
scientific decision, certificate scope and preserved conditions.

## Mathematical Basis

The integer affine method recovers integer coefficients of `y = a*x + b` from
the supported source grammar. Its extrema over a closed interval occur at the
two endpoints. Both the full image and the integer witness must satisfy the
declared input and output contracts.

The guard-band method compares the closed observation interval
`[observed-bound, observed+bound]` with the tolerated prediction interval.
Containment passes, disjointness fails, and partial overlap remains unknown.
All bounds use exact rational arithmetic in matching declared coordinates.

The finite-population method tests the largest null success count
`K0 = ceil(N*minimum_fraction)-1`. It sums the exact hypergeometric upper tail
for the fixed population and sample. Its checker independently counts success
assignments to the population. Support requires `p <= alpha`, conditional on
uniform selection without replacement before outcomes and one correctly
classified observation for every sampled unit, with all sampled units retained.

## Source Identity

These SHA-256 digests identify the current calculation and checker files.
Component revisions also fix their declarations, fixtures and documentation.

| Current Source | SHA-256 |
| --- | --- |
| `integer-affine/run.py` | `7bd4d5cf3bcdea713a41e5c47b59aae6894015f16e86c04a151b4af2c5a2fcd1` |
| `integer-affine/check.py` | `5715e17fa58c6689266d7c52214e7271094f90d29d9146f1e0195e5349714733` |
| `measurement-guard-band/run.py` | `5daa14e53aafdb7fdca47991b721a3d5dd0c4eb9e96d926b6dbbcadcce81834e` |
| `measurement-guard-band/check.py` | `f4c472768e3ac61b4621d189b25b1145e94e0fb9a32f9e1d0a21d37f1fac34f4` |
| `finite-population/run.py` | `adf8f20bc45bdd64f90e62d7c01a7fff8d370835f6c3093ff431a53de81e2c3e` |
| `finite-population/check.py` | `1278a89cdea4e988442ded058ff08b3d8c28f76147abb8a045c210944095e96c` |

## Evidence Boundaries

The methods report unverified deployment or physical premises explicitly.
No mathematical certificate silently authenticates caller-declared provenance,
turns a simulation into a physical measurement, or establishes a random sampling
design. Each component's README describes the exact boundary.

## Related Components

`authoring/earth/finite-linear-proof/` checks feasibility, objective consistency
and optimality of bounded optimization candidates.

`authoring/health/paqmon-sensor-calibration/` fits an ordinary least-squares
calibration model. Its scope excludes reference uncertainty and traceability.

## Checks

Run `python -B -m unittest -v test_methods` from this directory with the Noema
development interpreter. It includes real driver calls, all nine public-API
qualifications, exact small-population enumeration, invalid source programs,
contract and coordinate conflicts, altered observations, missing conditions,
and tampered certificates. All generated libraries and engineering projects
are temporary.
