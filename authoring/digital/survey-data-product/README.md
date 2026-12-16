# Software Carpentry survey data in SQLite

The [definition](component.json) declares the CSV resources, run and independent checking steps, plus both fixed cases. Select its exact revision with `advance` and supply `inputs.request`. Follow the [qualification commands](../../README.md#qualify-a-fixed-component) with `--component survey-data-product` to replay the comparisons.

The component builds `antarctic-survey.sqlite` from four public CSV files at a pinned revision. The result includes the SQLite file bytes, SHA-256 digest and selected report. The database contains the `Person`, `Site`, `Visited` and `Survey` tables, primary and foreign key constraints, and query indexes. Empty input fields remain SQL NULL. Run `inventory` for row counts, missing values and summaries by measurement type, or `radiation_by_site` for a join by site.

`run.py` records the digest of each CSV file. All four come from Software Carpentry's `sql-novice-survey` at commit `54132d71b4c0b42572999b8f7c839ff8c8a92feb`.

| CSV | SHA-256 |
| --- | --- |
| person | `7dbcaa538cadc97184606584550bf0937d8755f55835f3a445af003c7257d488` |
| site | `f6a36635e49c4a1415427849887c465358841d1b6e4aba5aa2a358231516e46a` |
| survey | `9a22b1b5265176b570d18f99763ba54c5b91aaa2354c6d95ff09e74bfb395b17` |
| visited | `d29fa519099c31a912d765e16577164a9dcad5556e23ad62738139aa26d823b0` |

The Antarctic survey data serves as a teaching example. It cannot support conclusions about real environmental monitoring. The upstream tutorial uses CC BY 4.0. The build retains the upstream table fields and attribution, and the resources include the license file. The component authors wrote the code under the MIT license. It uses only csv, sqlite3 and hashlib from the Python standard library.

The generated database ships with the component as `resources/antarctic-survey.sqlite` with SHA-256 `52764c2db95c0de5ba1e4ffcf12ae1db5f430c88cf2644854ae76f759939472b`. `check.py` runs integrity_check and foreign_key_check on the SQLite file in the result, checks structural counts and recomputes the SQL reports. `oracle.py` independently computes the reports from the pinned CSV files without opening SQLite.

CPython 3.12.3 and SQLite 3.45.1 produced this database. If a version change alters the SQLite page format and the resulting digest, rerun the build and update the qualification data.
