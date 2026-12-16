# Instrument replay at Bor

The instrument takes a sampling protocol in `request`, a linear calibration model in `model` and three hourly raw collocation readings in `observations`. An existing model can be used directly without refitting it or passing the entire calibration report to the instrument.

## Start from a calibration request

Select [instrument-study](../../studies/instrument-study/component.json) as the explicit root. Supply its `calibration`, `sampling` and optional `observations` inputs. The definition calls the calibration component and binds its model to instrument replay. All concepts use the prefix `urn:noema:concept:`. The replay observations must select the correct channels and three consecutive hours. The complete 522-hour B2 window is too long.

For example, train on all of B1, pair PM25_M1 with PM25_SEPA and hold out the interval from 2025-09-09 18:00:00 to 20:00:00 inclusive. Keep the time labels from the source data.

The PAQMON calibration component returns its own training and holdout report. Its definition also projects a model and observations from that report. The observations include sensor and reference columns, units, CSV digest and raw readings. They contain no predictions. The instrument component can also be selected directly with `request`, `model` and `observations`. `prepare.py` constructs calibration requests for local regression tests. The study's explicit input bindings determine runtime composition.

## Change the holdout window

Run the selected study with the initial inputs. On the next `advance`, set `action="revise"` and `run` or `base` to the first run ID. Use `change` to supply the new `sampling` protocol and `observations`. The unchanged pure calibration is eligible for reuse under its exact contracts, inputs, source, code and environment. The replay consumes the new values. Inspect `work`, `reused` and original event IDs to verify what actually ran.

The `m1-range` case uses three records starting at 2025-09-11 16:00:00. The third raw value exceeds the range seen in training. The instrument retains the reading, suppresses the concentration and returns an overall verdict of `unknown`. A passing execution check confirms that the instrument recognized the out-of-range value. It does not qualify the device.

The model and observations can come from different runs when explicitly supplied. The independent check still verifies the original CSV source, site, particle size and channel, units, time window, training range, coefficients, full HAC covariance, residuals and actual source rows. The four fixed cases in [component.json](component.json) preserve their independent high-precision reference models and raw readings. The [study acceptance driver](../../../tools/accept_studies.py) verifies the 2/1 scientific-call sequence and the `pass` to `unknown` change. Follow the [current commands](../../README.md) and inspect `results.instrument` in `acceptance.json`. A caller's source declaration retains its provenance and conditions without independently authenticating a measurement.
