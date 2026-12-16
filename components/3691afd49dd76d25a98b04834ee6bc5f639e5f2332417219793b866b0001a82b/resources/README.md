# Offline ECG record and decoding

`100.dat` and `100.hea` are the original files for record 100 in the PhysioNet MIT-BIH Arrhythmia Database 1.0.0. `manifest.json` gives the source, byte count, SHA-256 and attribution for each file. The Open Data Commons Attribution License v1.0 applies. Retain the attribution in the manifest and cite the database record and the paper by Moody and Mark.

Keep both files together in `resources/` and pin their original bytes by SHA-256. Playback verifies both digests and fails on missing or changed files. It requires no additional data or connection to PhysioNet.

WFDB format 212 packs two signed 12-bit ADC counts into each three-byte sample frame. The header specifies an ADC zero of 1024, gain of 200 counts/mV and sampling frequency of 360 Hz. Convert each count with `mV = (count - 1024) / 200`.

This delivery covers digital signal decoding and unit conversion. Playback provides no diagnostic annotation or evidence of clinical suitability.
