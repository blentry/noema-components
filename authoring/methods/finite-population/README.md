# Finite Population Upper Tail

Inputs are `request` and the actual sample record. `request.sample` pins the
original JSON artifact. `actual` must match it with JSON types preserved.
The sample contains the unique ordered population and observations of exactly
`{id, success}` with genuinely boolean success values. The protocol fixes the
population digest, ordered unique sample IDs, significance alpha and minimum
success fraction. Its `port` and `input` are explicit labels for the reported
output and fixed input sample.

The method requires `0 < alpha < 1` and `0 < minimum_fraction <= 1`. With N
population units and threshold f, the largest null success count is
`K0 = ceil(N*f)-1`. At observed k successes in n draws, the producer sums the
exact hypergeometric upper tail under K0. The checker independently fixes the
sample positions and counts assignments of K0 successes to the population.
Both use exact integers and rational normalization.

The requested fraction is supported only if `p <= alpha`. Lack of support
remains unknown and does not prove a contrary population fraction. A supporting
decision always carries both conditions verbatim:

- sample IDs selected uniformly without replacement before outcomes
- one correctly classified outcome per sampled unit, all sampled units retained

The certificate explicitly states `conditional_on_sampling_design`. Neither
the algorithm nor its checker proves that sampling was random, preselected,
independent of outcomes, or correctly classified in the real world. Caller
`scope` and `basis` are retained. A successful report-integrity claim does not
remove these conditions. Removing them causes the checker to reject the report.

Fixed cases cover a zero null tail, an insufficient sample, and the exact alpha
boundary. Focused tests also compare probabilities with exhaustive enumeration
of small populations and reject changed populations, reordered/missing units,
altered outcomes, type-confused booleans, and changed protocol digests.
