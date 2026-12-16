# Public sources and interchangeable backends

These sources help define the semantics, lifecycle, model interfaces, and verification methods for the proposed designs. They do not directly determine which components belong in the Noema catalog.

## Systems engineering and modeling

- OMG SysML v2, KerML, and API/Services help define the limits of interoperability for model semantics, system structure, behavior, requirements, and analysis and verification cases. <https://www.omg.org/sysml/>
- The NASA Systems Engineering Handbook provides examples of lifecycle stages, technical processes, system analysis, integration, and verification checkpoints. <https://www.nasa.gov/reference/systems-engineering-handbook/>
- Arcadia and Capella illustrate how to move from functional analysis through logical and physical architectures, including the transitions between levels. <https://www.eclipse.org/capella/>
- ISO/IEC/IEEE 15288 and 12207 provide a basis for cross-checking system and software lifecycle processes. <https://www.iso.org/standard/81702.html>

## Analysis, simulation, and optimization

- FMI and FMPy help define what simulation tools can exchange and how they can participate in co-simulation. <https://fmi-standard.org/>
- OpenModelica supports equation-based modeling, dynamic simulation, and control system prototyping. <https://openmodelica.org/>
- OpenMDAO provides a framework for variables, constraints, drivers, and couplings in multidisciplinary analysis and optimization. <https://openmdao.org/>
- OpenFOAM, NGSolve, Nutils, and Gmsh support field analysis, meshing, boundary conditions, discretization, and convergence studies. <https://www.openfoam.com/> <https://ngsolve.org/> <https://nutils.org/> <https://gmsh.info/>
- EnergyPlus models building energy use and HVAC operation. <https://energyplus.net/>
- pandapower and PyPSA support power flow analysis, optimization, and energy system studies. <https://www.pandapower.org/> <https://pypsa.org/>

## Design, manufacturing, and infrastructure

- KiCad supports electronic schematics, PCB design, rule checks, and fabrication files. <https://www.kicad.org/>
- FreeCAD supports parametric geometry, assemblies, and the exchange of geometric models. <https://www.freecad.org/>
- OpenROAD automates the physical implementation of digital chips. <https://theopenroadproject.org/>
- IfcOpenShell and IfcTester support reading and writing IFC models, checking rules, and delivering building information. <https://ifcopenshell.org/>
- GDAL, PDAL, and QGIS support geospatial data conversion, point cloud processing, spatial analysis, and map delivery. <https://gdal.org/> <https://pdal.io/> <https://qgis.org/>

## Data, verification, and evidence

- SciPy and R support statistics, numerical analysis, fitting, uncertainty analysis, and independent reference calculations. <https://scipy.org/> <https://www.r-project.org/>
- OR-Tools supports constraint programming, scheduling, allocation, and combinatorial optimization. <https://developers.google.com/optimization>
- StrictDoc, Doorstop, and ReqIF provide references for managing requirements, tracing relationships, and exchanging documents. <https://strictdoc.readthedocs.io/> <https://github.com/doorstop-dev/doorstop> <https://www.omg.org/reqif/>
- W3C PROV-O describes provenance relationships among runs, materials, entities, and the results they produce. <https://www.w3.org/TR/prov-o/>
- W3C SHACL provides a reference for expressing structural constraints on RDF source material. <https://www.w3.org/TR/shacl/>

## Selection principles

Favor approaches with public specifications, offline execution, machine-readable exports, multiple real-world examples, and interchangeable backends. Each source supports only what it explicitly covers. Where sources differ, the proposed design must reflect those differences in its scope and in the limits of its evidence.
