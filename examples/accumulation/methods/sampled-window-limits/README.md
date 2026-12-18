# Sampled window limits

`urn:noema:component:sampled-window-limits` checks the recorded states of a
zero-order-held trajectory against inclusive limits. This is a statement about
the supplied rows only. It does not bound excursions between samples, verify
the model that generated them, or establish physical applicability.

## Inputs

`trajectory` has the exact output contract of `held-sequence` without its
producer binding. It carries `dt_s`, `hold` (`zoh`), `state_units`, the
`channel_units` map, `states` and a list of `conditions`. Row zero is the
initial state. Each row must contain one finite number per state, even outside
the windows. No input data is interpolated or converted.

`policy.state_names` gives the unique, ordered coordinate names. This is a
caller declaration: the trajectory contract supplies units but does not
require names. If a trajectory also provides names they must agree. Both
positive `dt_s` values must match exactly. Each unique window `id` identifies
a state by name, zero-based `index` and exact `unit`. Several windows may
refer to the same state. Both endpoints are included, so a single row is a
valid window. Specify `min`, `max`, or both in that unit. Equality passes.

```python
from run import run
from check import check

inputs = {
    "trajectory": {
        "dt_s": 0.5, "hold": "zoh", "state_units": ["V"],
        "channel_units": {"drive": "A"}, "conditions": [],
        "states": [[8], [2], [5], [2]],
    },
    "policy": {
        "dt_s": 0.5, "state_names": ["voltage"], "windows": [
            {"id": "late", "state": "voltage", "index": 0, "unit": "V",
             "start_step": 1, "end_step": 3, "min": 2, "max": 4}
        ],
    },
}
output = run(inputs, {})
assert check({**inputs, **output}, {})
assert output["report"]["verdict"] == "fail"
assert output["report"]["windows"][0]["first_violation"] == 2
```

## Evidence and delivery

`report.windows` echoes the rules in policy order. The extrema use the first
absolute step on ties. `first_violation` is the first out-of-range step, or
`null` if there is none. One breach makes the overall verdict `fail`. Invalid
or missing data never passes: the application may request a missing input or
reject its schema. The standalone evaluator returns `unknown`, a `reason` and
no partial rows for invalid data, and the scanner rejects it.

`run.py` uses extrema of slices. `check.py` independently resolves coordinates
by name and scans rows in chronological order. The required `integrity` claim
checks the report, **not** compliance. The optional `result` claim reports
compliance only under that check. A genuine breach can have valid integrity.
The report preserves trajectory conditions; Noema also tracks conditions on
both actual input sources. A conditional judgment is not an unconditional
pass. `physical_applicability` remains `unknown` and needs separate evidence.

The `limits` delivery contains both standalone Python programs, this guide
and the license. No third-party packages are needed for them. The qualification
oracle compares the full report against hand-worked synthetic tables for
ties, excursions and incompatible units. Run `python -B -m unittest discover`
in this directory with Noema installed to also exercise qualification,
reassessment and delivery in temporary projects.
