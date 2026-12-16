# Measurement Guard Band

Inputs are `request` and a prediction record `actual`. The request contains a
pinned JSON measurement, its JSON Pointer, acquisition, instrument, subject,
unit, coordinate facts, calibration-basis artifact, absolute uncertainty bound,
absolute tolerance, scientific `scope` and `basis`.

Prediction and observation must have exactly equal subject, unit and coordinate
maps. Coordinate fields can carry role, quantity kind, property, frame, positive
direction, environment, geometry and protocol. There is no automatic conversion.
Calibration and uncertainty must match the observation's declared instrument,
unit and acquisition. Empty or shared prediction acquisition declarations,
declared simulation, and conflicting material acquisition are rejected.

For prediction a, observation m, absolute error bound r and tolerance t, with
r and t nonnegative, the exact decision is:

- pass if `abs(a-m)+r <= t`
- fail if `abs(a-m)-r > t`
- unknown otherwise

The checker instead tests containment or disjointness of the two closed
intervals. Qualification includes an inclusive boundary, uncertainty overlap
and a fully disjoint interval.

## Physical Evidence Limit

The observation and calibration artifacts are fixed and their digests retained.
The method does not authenticate a calibration, validate an instrument, inspect
an upstream prediction implementation, or certify the completeness/truth of a
caller-provided acquisition list. `physical_validation.verdict` always remains
`unknown`, with the real independent measurement, valid calibration and correct
coordinate/provenance premises preserved explicitly. Matching scalar values or
passing the guard band cannot discharge those premises.

Physical validation additionally requires evidence of calibration validity,
independent acquisition and the stated coordinates. A reported numeric pass
is not by itself a physical validation certificate.
