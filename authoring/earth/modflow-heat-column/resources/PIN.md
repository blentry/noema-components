# MODFLOW 6.6.1 • ex-gwt-stallman

## Fixed comparison protocol

Use the USGS Linux x86-64 release on Ubuntu 24.04. Reproduce each fixed
numerical temperature with absolute tolerance **1e-8 °C**, relative tolerance
**0**. This project choice uses the scale of the fixture's `trans.ims`
inner and outer DVCLOSE settings (1e-8) and the last decimal place in
`trans.cnc` (8 decimals). The fixed binary and double-precision output
permit comparison on this scale. Absolute differences are independent
of the temperature origin. These settings describe repeatability of this
run. Solver stopping criteria alone give no error bound for the PDE.

* Run all 600 stress periods of 525600 s, 6 steps each. Read the last step
  of every period, with all 120 layers present in order. Temperature is
  the transported concentration in this heat analogue.
* Compare layers 0, 1, 2, 10, 20, 40, 80, 119 (zero-based, as in the
  earlier qualification) at **every** period end. At the example's
  284349600 s (period 541), also compare all 120 layers.
* Report the maximum absolute difference and root mean square difference
  against the continuous Stallman solution over the sampled time series
  and the full period-541 column. The analytical comparison is descriptive.
  It has no pass threshold or field accuracy interpretation. Use the
  upstream plot's layer-top depths, positive down. The discrete boundary
  holds the period-start value, while the analytical curve is evaluated
  at the output time. For period 541 the surface values are 10 °C and
  about 10.522642 °C, respectively. The initial column is uniformly 10 °C.

## Input and reference provenance

* [USGS Linux release](https://github.com/MODFLOW-ORG/modflow6/releases/download/6.6.1/mf6.6.1_linux.zip)
  SHA-256 `963d55389cf1bc3c994ccb71f54b5d202d194f7ae4d105ec3e4eca9d3a13e89f`.
  Member `mf6.6.1_linux/bin/mf6` SHA-256
  `b0e4f30e0bde8ae19f7541e55edeed74bb98f7a6bb5b6ce4c2879a0d2b7c5961`.
* `resources/ex-gwt-stallman.zip` SHA-256
  `a7a689b1f1daa2b268908bef3fcebc3da7113bfe27401fa8e9006b343cae3a27`
  copies the earlier `stallman-heat-column` fixture. All 20 files match
  `mf6.6.1_linux/examples/ex-gwt-stallman/` byte for byte. The distribution's
  shell launcher is omitted.
* [USGS example script](https://github.com/MODFLOW-ORG/modflow6-examples/blob/294fef945ed0f4863e6170827e6ddf00246e7e22/scripts/ex-gwt-stallman.py)
  supplies parameters, depth convention, time and [Stallman solution](https://doi.org/10.1029/JZ070i012p02821).
* For the fixed values in `cases.json`, run the release executable directly
  on the example extracted from the upstream archive. Independently read
  `trans.ucn` with FloPy 3.10.0, NumPy 2.4.6, via
  `HeadFile("trans.ucn", text="CONCENTRATION", precision="double")`.
  Use `get_times()` and `get_alldata()[:, :, 0, 0]`, retaining the eight
  columns and row 540. SHA-256 of the independent run's `trans.ucn` was
  `88f31d8ffc6026f42b00615a36352a5bbe10b14f57d217da2911a81995a470be`.
  This freezes an independent execution and reader
  of the same solver. The component uses Python's struct module. The
  numerical references are project-generated, with the eight period-541
  anchors taken from `authoring/earth/evidence/stallman-mf6-qualification.json`
  (SHA-256 `e86a4cebd1c93de151643935960f96ab175571b4d80ebbb42bc6324f8228f50f`).
  That run reported a 120-layer maximum absolute difference of
  0.5764565062587685 °C and RMSE of 0.16327738902142494 °C.

## Offline use

Prepare the kit once with `python3 tools/offline_mf6.py prepare B`.
Run `python3 tools/offline_mf6.py rebuild B R` on the offline host.
In the native sandbox set `MF6_EXE=/runtime/mf6/mf6`. The component
only needs Python 3.12's standard library and this executable at runtime.
