# Asset provenance and licenses

- EnergyPlus and the upstream `5ZoneAirCooled.idf` are supplied under the terms in `ENERGYPLUS-LICENSE.txt`. Section 4 restricts use of the name. The IDF is the unmodified upstream test file from v26.2.0.
- The Chicago O'Hare EPW comes from the EnergyPlus v26.2.0 WeatherData subset. The header identifies the NREL TMY Data Set (2008), WMO 725300 and a typical source period of 1973 to 2005. The distribution did not include a separate license notice for this EPW. Retain the full header and attribution. Check applicable data terms before distributing the weather file separately.
- `derived-reference.json` records values obtained by running this component on the pinned model and weather inputs. EnergyPlus did not publish these values as a benchmark.
- See `SOURCES.json` and `SHA256SUMS` for the installer URL, version, commit and asset digests.
