# Instrument replay at Bor

The instrument takes a sampling protocol in `request`, a linear calibration model in `model` and three hourly raw collocation readings in `observations`. An existing model can be used directly without refitting it or passing the entire calibration report to the instrument.

## Start from a calibration request

Supply concrete values for `ParticulateInstrumentSamplingReplayRequest` and `SensorCalibrationIndependentTemporalHoldoutRequest` and request a `ParticulateInstrumentAcquisitionAndUncertaintyReport`. All concepts use the prefix `urn:noema:concept:`. The calibration request must select the correct channels and three consecutive hours. The complete 522-hour B2 window is too long.

For example, train on all of B1, pair PM25_M1 with PM25_SEPA and hold out the interval from 2025-09-09 18:00:00 to 20:00:00 inclusive. Keep the time labels from the source data.

The PAQMON calibration component delivers its own training and holdout report. It can also supply two separate outputs from that report, `ParticulateLinearCalibrationWithHAC` and `ParticulateHourlyCollocationObservations`. The latter includes the sensor and reference columns, units, CSV digest and raw readings. It contains no predictions. The instrument does not prescribe a calibration component. `prepare.py` constructs the corresponding calibration request only for local regression tests and plays no part in the runtime workflow.

## Change the holdout window

Request only the instrument report on the first call. On the second `advance`, set `base` to the first receipt and use `change` to supply the new protocol and observations. The core retrieves the checked model from an earlier execution, leaving only the replay to run again.

The `m1-range` case uses three records starting at 2025-09-11 16:00:00. The third raw value exceeds the range seen in training. The instrument retains the reading, suppresses the concentration and returns an overall verdict of `unknown`. A passing execution check confirms that the instrument recognized the out-of-range value. It does not qualify the device.

The model and observations can come from different runs. The independent check still verifies the original CSV source, site, particle size and channel, units, time window, training range, coefficients, full HAC covariance, residuals and actual source rows. The four fixed inputs in `cases.json` come from their respective independent high-precision reference models and raw readings. The expected results remain unchanged. The [MCP acceptance test](../../earth/README.md) also exercises composition with calibration and direct reuse. See `spec.json` for data attribution and the limits of the method.
