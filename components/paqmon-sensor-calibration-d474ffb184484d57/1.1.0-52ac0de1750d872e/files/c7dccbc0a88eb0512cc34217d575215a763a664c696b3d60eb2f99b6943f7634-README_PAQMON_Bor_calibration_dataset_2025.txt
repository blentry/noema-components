PAQMON Bor Calibration Dataset 2025
===================================

Associated manuscript
---------------------
"Sensor-Specific Calibration of Low-Cost PM2.5 and PM10 Measurements Using Classical,
Temporal, and Quantum Machine Learning"

Authors
-------
Alexander Uzhinskiy
Dušan Topalović
Mariia Khvostova
Nikola Mirkov
Viša Tasić

Dataset description
-------------------
This CSV contains the measurement data used for model development and evaluation in the
associated manuscript. It is a subset of a broader 2025 field measurement campaign at
AQMS Bor Institute IRM, Bor, Serbia.

Only the two continuous observation blocks used in the study are included:

B1: 2025-08-19 12:00 to 2025-09-01 08:00 — 309 hourly observations
B2: 2025-09-09 18:00 to 2025-10-01 11:00 — 522 hourly observations

Total: 831 hourly observations.

The deposited dataset contains complete observations for all variables used in the
sensor-calibration models. No missing-value imputation was applied to these records.
Periods outside B1 and B2 were not used in the modeling analysis and are not included
in this deposited dataset.

Variables
---------
Date
    Hourly timestamp reproduced from the source measurement file.
    No timezone conversion was applied during preparation of this dataset.

PM10_SEPA
    Reference PM10 concentration measured by the GRIMM EDM180 at AQMS Bor Institute IRM.
    Unit: µg/m³.

PM25_SEPA
    Reference PM2.5 concentration measured by the GRIMM EDM180 at AQMS Bor Institute IRM.
    Unit: µg/m³.

T_M1, T_M3, T_N48
    Air temperature measured by the AM2302/DHT22 sensor integrated in the corresponding
    PAQMON 1.0 unit.
    Unit: °C.

rH_M1, rH_M3, rH_N48
    Relative humidity measured by the AM2302/DHT22 sensor integrated in the corresponding
    PAQMON 1.0 unit.
    Unit: %.

PM10_M1, PM10_M3, PM10_N48
    Raw PM10 measurement from the NOVA SDS011 sensor in the corresponding PAQMON 1.0 unit.
    Unit: µg/m³.

PM25_M1, PM25_M3, PM25_N48
    Raw PM2.5 measurement from the NOVA SDS011 sensor in the corresponding PAQMON 1.0 unit.
    Unit: µg/m³.

Data selection
--------------
The original campaign workbook contains additional periods and additional environmental
variables. The deposited dataset intentionally includes only the observations and variables
used in the study.

Variables present in the broader source workbook but not used as model inputs, and therefore
not included here, are:
T_SEPA, rH_SEPA, V_SEPA, dd_SEPA, p_SEPA, and SO2_SEPA.

Calibration tasks
-----------------
PM2.5 target: PM25_SEPA
PM10 target: PM10_SEPA

For each PAQMON unit (M1, M3, N48), the model predictors were:
- the corresponding raw PM fraction;
- temperature measured by that PAQMON unit;
- relative humidity measured by that PAQMON unit.

File information
----------------
File: PAQMON_Bor_calibration_dataset_2025.csv
Rows: 831 data rows + 1 header row
Columns: 15
Encoding: UTF-8
Delimiter: comma
Timestamp format: YYYY-MM-DD HH:MM:SS
Missing values: none

SHA-256
-------
6538a4da0abfc9c86e4604670a0a497ea2ad6c5f71c45f425a634981668c97b7

Notes
-----
The data values were extracted directly from the source workbook for the two study periods.
No model predictions, calibrated concentrations, derived performance metrics, or analysis
scripts are included in this deposit.
