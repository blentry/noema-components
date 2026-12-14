# IFC floor area inventory

The sole input, `request.ifc_path`, is a local path to an IFC4 or IFC4.3 file. The component reports the GlobalId, name, IfcBuildingStorey and explicitly declared area of each IfcSpace, along with the total area. It converts all areas to m². It reads `Qto_SpaceBaseQuantities.NetFloorArea` first and falls back to `GrossFloorArea`. If both are missing, it reports an error without attempting to estimate area from the mesh.

The component authors created the offline IFC4 fixture `resources/Two-Zone-IFC4.ifc` with IfcOpenShell 0.8.3.post2. It contains two spaces with declared areas of 48 m² and 144 m². The component independently rereads the fixture and checks the total of 192 m². IfcOpenShell uses LGPL-3.0-or-later and includes its copyright notice in the installation wheel.
