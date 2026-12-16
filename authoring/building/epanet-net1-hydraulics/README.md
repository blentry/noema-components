# Hydraulic simulation of the EPANET Net1 water distribution network

The entry point is `run(inputs, parameters)`. The only input key is `request`. The optional `request.duration_s` defaults to 86400 seconds. Specify a whole number of hours in seconds, from 3600 to 86400 inclusive.

```json
{"request": {"duration_s": 86400}}
```

The results include hourly reports from 0 seconds through the end of the run. Each node reports hydraulic head, pressure head, elevation and demand in m, m, m and m³/s, respectively. Each link reports its start and end nodes, type and signed flow rate in m³/s. Net1 uses US customary units for input. WNTR converts the values to SI units for reporting.

`resources/` contains the pinned network and the upstream EPANET binary test reference. It also includes the MIT license for EPANET and the BSD 3-Clause license for WNTR. The component requires WNTR 1.3.2 and the dependency versions pinned in `component.json`. Tests ran on Ubuntu 24.04.4 x86_64 with CPython 3.12.3. The component checks the reproducibility of the upstream example and verifies the hydraulic equations. These checks cannot establish that other networks or real facilities meet design requirements.
