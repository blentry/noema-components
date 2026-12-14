# ECG signal chain and replay

The waveform, WFDB header and manual rhythm annotations come from record 100 of the PhysioNet MIT-BIH Arrhythmia Database under ODC-By 1.0. See `manifest.json` for each file's origin, size, SHA-256 and attribution. `record-100-beat-annotations.json` expands `100.atr` into MIT-BIH beat symbols and sample indices. The derived annotations and independent case references were prepared using WFDB Python 4.3.0, SciPy 1.18.1 and NumPy 2.5.5. Runtime code uses the Python standard library.

Playback converts MLII counts to mV using the header's ADC zero of 1024 and gain of 200 counts/mV. A first-order high-pass filter at 0.5 Hz feeds a first-order low-pass filter at 40 Hz. Sampling is at 360 Hz, with up to 10 seconds of preceding data to initialize the filters. A simulated 16-bit ADC with a range of ±5 mV quantizes the result, which is converted back to input-equivalent mV.

The detector uses a positive 0.35 mV threshold, local maxima and a 250 ms refractory period. Only the evaluation reads the reference annotations. It matches events one to one within the requested time window (80 ms in the supplied cases).

This offline experiment uses first-order discrete approximations and a simple single-lead detector. It supports comparison against annotated observations. It does not qualify a hardware implementation, an anti-aliasing design, a clinical QRS detector or a medical device.
