# FHIR sample and content identity

`ekg-sample-data.json` is an extract from the official HL7 FHIR R4 Observation SampledData example. It retains the Observation ID, status, measurement code, time and three SampledData segments. Locally authored text labels replace the original MDC/IEEE channel codes. `manifest.json` records provenance, transformations and digests.

FHIR specification content is available under CC0 1.0 Universal. Third-party terminologies have separate terms. The copy here omits the MDC codes and retains the FHIR fields and numeric samples. Pin the JSON file by SHA-256. Execution is offline and uses no third-party packages.

The R4 reader checks the structure of `origin`, `period`, `dimensions` and the samples. A single ASCII space separates values. It preserves the special tokens `E` (error), `L` (below the detection limit) and `U` (above the detection limit). Conversion uses `origin + raw * factor`, with `factor` defaulting to 1.

The illustrative record tests parsing and numeric conversion. A separate synthetic case covers interleaved dimensions and special tokens. Neither case qualifies a hardware measurement.
