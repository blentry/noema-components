# PAQMON measurements and license

`PAQMON_Bor_calibration_dataset_2025.csv` contains all 831 hourly records from a 2025 co-location study at the monitoring station in Bor, Serbia. The reference instrument was the GRIMM EDM180 at AQMS Bor. NOVA SDS011 sensors in the PAQMON devices measured PM2.5 and PM10. The upstream notes give the exact B1 and B2 dates, column units and instrument sources. The CSV and notes are unmodified Zenodo downloads. `manifest.json` records the source, byte counts, SHA-256 and Zenodo MD5 digests.

The data license is CC BY 4.0. See `LICENSE-DATA-CC-BY-4.0.txt` in the component directory. Redistribution must retain the authors, title, DOI and license attribution in the manifest and identify the derived case data. The fixtures select time blocks and columns without changing or imputing observations. NumPy ordinary least squares provides independent reference coefficients.

The fit predicts the co-located reference from a single sensor reading and reports model standard errors. The cases cover M1 PM2.5 and N48 PM10. The published model also used temperature and relative humidity. This component checks only the single-variable fit. Its standard errors assume independent residuals with constant variance, although the hourly observations are temporally correlated. They cannot serve as a calibration certificate or a traceable uncertainty estimate.
