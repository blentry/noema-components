# Annual thermal loads for BESTEST cases 600 and 910

A single request runs two EnergyPlus 8.8 cases with the same Tucson weather file. Case 600 is the baseline. Case 910 combines high thermal mass with shading on the south facade. Each run returns 8760 hourly temperature and thermal load readings. Set `request.case_numbers = ["600", "910"]` and point `energyplus_executable` to the EnergyPlus 8.8.0 binary.

For each case, the output gives the annual thermal energy in MWh alongside three references. These are the integral of the hourly results from a local rerun, the case result in the upstream BESTEST-GSR v25.2 release, and the historical GSR summary for OpenStudio 3.11 / EnergyPlus 25.2.

The run logs in the upstream v25.2 case ZIP identify the binary as EnergyPlus 25.1.0-1c11a3d85f. The component retains that version string and the small `results.json` files for cases 600/900/910. It stores the 25.2/3.11 values from the historical GSR table separately. This lets engineers compare both sources with the local 8.8 reference without conflating their results.

The offline evidence covers only the two simulated cases. It does not establish compliance with ASHRAE Standard 140. The project does not include the standard's numerical acceptance tables, so the checker issues no pass/fail verdict against the standard. Engineers with authorized access to the standard can check the local rerun, upstream release and historical values independently.
