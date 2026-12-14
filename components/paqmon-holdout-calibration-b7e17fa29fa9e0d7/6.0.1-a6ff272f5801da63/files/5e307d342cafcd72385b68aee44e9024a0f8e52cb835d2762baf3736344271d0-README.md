# PAQMON temporal holdout and uncertainty

The CC BY 4.0 release includes the original CSV and the accompanying Zenodo notes. See `manifest.json` for authors, DOI, digests and attribution. The original data contain 831 hourly observations, 309 in B1 and 522 in B2. The original README gives the units and column definitions.

Fit only on B1, then apply the fixed coefficients to the separate B2 window. Neither group includes the gap between windows. For PM2.5, use M1 with GRIMM PM25_SEPA as reference. For PM10, use N48 with GRIMM PM10_SEPA. The B2 sensor readings supply prediction inputs. The B2 GRIMM values are reserved for subsequent bias, absolute error, root mean square error and interval coverage calculations.

## Reusing the model

`result.model` is independently deliverable. `object` and `variables` identify the station, device, particle size, columns and units. The `relation` and `coefficients` give the predicted reference concentration `intercept + slope * x` for an hourly reading `x` of that particle size. `source` records the DOI, CSV digest, fit method, training window and sample count. `applicability.sensor_range` is the closed interval of training readings. Holdout scoring includes all holdout points. Instrument replay reports a calibrated concentration only if both the original and decoded readings fall within that interval.

## Uncertainty and scope

`uncertainty.coefficient_covariance` contains the three independent elements of the symmetric Newey-West HAC covariance matrix. The estimator uses a Bartlett window with 24 hourly lags and a finite-sample correction of `n/(n-2)`. The mean response variance is `intercept_intercept + 2*x*intercept_slope + x²*slope_slope`. Add the training residual variance, take the square root and multiply by 1.96 to obtain the half-width of an approximate 95% individual prediction interval. The finite-sample approximation and fixed lag choice give no coverage guarantee. A separate time window tests transfer across periods. Other seasons or sites require separate evidence.

Pin the CSV and upstream notes by the SHA-256 digests in the manifest. Both the calculation and the independent checker verify the CSV in the component's own `resources/` without downloading files.
