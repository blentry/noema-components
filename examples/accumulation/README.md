# Cross-project reuse: rotor, heater and coupled tanks

This offline example asks whether packaging a procedure saves more work than
sharing the same programs and wiring as ordinary files. The two [candidate
methods](methods/) are executable `noema.component/1` definitions, separate
from the published library. No extra service, planner or model is needed.

## Replay

Use Python 3.12 with Noema installed and a `mechanics` interpreter with
the versions declared by [the transition](../../authoring/motion/held-linear-transition/component.json).
The fixed calls also use `/usr/bin/python3` (3.12.3). From the component
repository root, choose fresh output directories. `RUNTIME` contains
`env/mechanics/bin/python`. Set `CORE` to the interpreter with Noema installed.

```bash
EXAMPLE=examples/accumulation
MECHANICS="$RUNTIME/env/mechanics/bin/python"
OUT=$(mktemp -d)
"$CORE" -B "$EXAMPLE/replay.py" "$OUT/chain" --mechanics "$MECHANICS"
"$CORE" -B "$EXAMPLE/portability.py" "$OUT/chain/B/handoff/bundle" "$OUT/transfer" --mechanics "$MECHANICS"
```

`chain/review.json` covers three separate paths for each of 18 tasks. Each
project has `submissions/` and `summary.json`. The latter records setup,
each change, actual calls and reuse, launches, I/O and stored bytes. The
Noema paths retain receipts and project ledgers. `transfer/portability.json`
records the new observation after removal of a temporary producer, the
returned decision and seven separate candidate qualification cases. The
original producer's evidence never becomes a receiving project's evidence.

```bash
"$MECHANICS" -B -m unittest discover -s "$EXAMPLE"
"$CORE" -B -m unittest discover -s "$EXAMPLE/methods/sampled-window-limits"
"$CORE" -B -m unittest discover -s "$EXAMPLE/methods/held-schedule-screen"
"$CORE" -B -m unittest discover -s "$EXAMPLE/reference"
```

## What Changes

1. [Rotor](rotor.py). `held-sequence` supplies the response to six held inputs.
   [Window assessment](methods/sampled-window-limits/README.md) reports the first
   occurrence of each extremum and violation over closed sample indices. The peak
   signed velocity is about 0.791536 rad/s at step 2. Changing 0.8 to 0.7 rad/s
   changes the verdict, not the trajectory. Moving the window to steps 3 through
   6 excludes that peak without resetting the physical state.
2. [Heater](heat.py). One node obeys `C dT/dt = P - G (T - Ta)`. The
   [schedule comparison](methods/held-schedule-screen/README.md) checks every
   declared pair and calls the existing engineering-study comparator. In the
   first example, A misses 297 K in the colder scenario, C exceeds 299 K, and B
   supplies 7,200 J. The independent balance integrates heat loss over each hold.
3. [Coupled tanks](tanks.py). The exchange flow is `k (V1 - V2)`, with a pump
   into tank 1 and demand on tank 2. Reuse the frozen comparison and re-establish
   the physical model, signed flows, volume balance and interior extrema. The
   first task selects B at 6 m3. A misses the terminal volume and C overfills tank 1.
   After a capacity violation, a linear continuation is diagnostic only.

The [intersample case](reference/continuous-counterexample.json) passes at both
sample boundaries. Tank 2 reaches about 5.90369 m3 inside the interval, exceeding
5.902 m3. The separate physical check excludes that plan. No sampled limit alone
proves a continuous bound. A successful integrity check means a report is supported
under its assumptions, not that a plan exists or that equipment has been validated.

## Comparison Rules

`base` can use all predecessor source files and ordinary reusable wiring with
the 81-entry library. `accumulated` transfers exact candidate packages. `direct`
uses Python functions and a persistent checked cache, without importing Noema.
All paths use the same scientific code, independent scanners and [closed-form
reference](reference/oracle.py). The final project of the packaged path requires
only the six-component closure exported by the heater study. Ties remain ties,
missing scenarios preclude selection, and an empty feasible set is explicit.

The registered comparison found no strict reduction in repeated responsibilities
over reusable files. Both candidates therefore remain examples. Sharing methods
worked, but much of the same work was avoided by sharing code. The direct path
also used fewer new calls in both migrations. Its in-process calls and content
cache do not implement Noema's claim ledger or current-evidence review. Do not
interpret timing or cache hits as human or AI effort. No model trial was run.
