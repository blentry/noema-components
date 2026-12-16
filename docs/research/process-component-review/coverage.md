# Coverage matrix

## Processes by domain

| Process | Main subject | Typical deliverables | Primary external backends | Related compositions |
|---|---|---|---|---|
| General engineering systems | Any system with boundaries, interfaces, and acceptance criteria | System boundary, architecture, verification matrix, release package | SysML v2, Capella, OpenMBEE | All |
| [Mechatronic and cyber-physical systems](components/process-02-mechatronic-cyberphysical-system.md) | Sensing, actuation, control, and the physical plant | Plant model, control strategy, closed-loop verification | OpenModelica, FMI, FMPy, OpenMDAO | Intelligent industrial equipment, scientific instruments |
| [Electronic products and PCB design](components/process-03-electronics-and-pcb.md) | Schematics, board-level interfaces, signals, and power supplies | A design ready for manufacture, rule checks, test plan | KiCad, ngspice, FreeCAD | Medical devices, energy equipment |
| [Digital chips and physical implementation](components/process-04-digital-chip-implementation.md) | RTL, logic synthesis, placement, and routing | Netlist, timing report, evidence of physical implementation | Yosys, OpenROAD, OpenLane | Scientific instruments, industrial control |
| [Industrial control equipment](components/process-05-industrial-control-device.md) | Process control, states, alarms, and safety | Control logic, state machines, simulation and commissioning package | OpenPLC, OpenModelica, FMI | Intelligent industrial equipment, energy equipment |
| Structural, fluid, thermal, and multiphysics analysis | Structures, fluids, heat transfer, and coupled systems | Parametric model, field results, convergence and uncertainty reports | FreeCAD, Gmsh, OpenFOAM, NGSolve, Nutils | Equipment, buildings, vehicles |
| [Power grids, energy storage, and energy equipment](components/process-07-grid-storage-energy.md) | Generation, storage, loads, and grid constraints | Dispatch plan, power flow results, protection scheme, operating limits | pandapower, PyPSA, EnergyPlus, OR-Tools | Building energy systems, intelligent industrial equipment |
| [Buildings and infrastructure](components/process-08-building-infrastructure.md) | Buildings, sites, pipe networks, and systems that support operations | Coordinated BIM model, energy use and maintenance plans | IfcOpenShell, IfcTester, EnergyPlus, QGIS | Building energy systems, vehicles |
| [Road vehicles, railways, civil aviation, spacecraft, and vessels](components/process-09-vehicles-aircraft-spacecraft-vessels.md) | Complex mobile systems and their mission environments | Mission scenarios, system decomposition, simulation and qualification evidence | OpenModelica, FMI, OpenMDAO, QGIS | Industrial control, scientific instruments |
| [Healthcare, pharmaceuticals, food, and consumer chemicals](components/process-10-health-pharma-food-chemicals.md) | Products, processes, risks, and batches | Process window, quality attributes, verification and release package | SciPy, R, OpenFOAM, QGIS | Medical devices, environmental resources |
| [Environment, agriculture, resources, and geospatial information](components/process-11-environment-agriculture-geospatial.md) | Spatial features, observations, resources, and interventions | Geospatial data pipeline, sampling design, forecasts, decision package | QGIS, GDAL, PDAL, R, SciPy | Building energy systems, energy equipment |
| [Software, AI, data, and digital services](components/process-12-software-ai-data-service.md) | Software systems, data products, and model services | Requirements, architecture, tests, release and monitoring package | Python, SciPy, R, StrictDoc, Doorstop | All |

## Cross-domain compositions

| Composition | Processes to connect | Interface details that need special verification |
|---|---|---|
| Intelligent industrial equipment | Mechatronics, industrial control, software, structures, and energy | Units of physical quantities, timing, states, and fail-safe behavior |
| Energy storage and grid equipment | Mechatronics, energy, control, thermal analysis, and software | Power flow direction, time scales, thermal boundaries, and dispatch constraints |
| Building energy systems | Buildings, energy, environment, and software | Spatial topology, weather data, occupancy models, and control intervals |
| Medical device software and hardware | Electronics, software, control, healthcare, and risk analysis | Boundaries between diagnosis and control, traceability, alarms, and scope of verification |
| Scientific instruments | Mechatronics, electronics, software, data, and experimental methods | Calibration, measurement uncertainty, sample traceability, and data provenance |

## Coverage criteria

The following topics help review a process's domain coverage. Authors select the topics relevant to its declared outputs and scope.

- Goal and boundaries
- Input materials and assumptions
- Structural or process decomposition
- Interface closure
- Comparison of alternatives
- Executable model or build plan
- Independent verification
- Operation or delivery
- Evidence package
- Change, recovery, and subsequent feedback

A single component can address several topics and deliver related results. Claims should identify the outputs they cover and retain the scope and limits of their supporting evidence.
