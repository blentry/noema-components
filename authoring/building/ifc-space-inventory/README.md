# IFC 建筑空间面积清单

唯一输入 `request.ifc_path` 是本机 IFC4/IFC4.3 文件路径。输出每个 IfcSpace 的 GlobalId、名称、IfcBuildingStorey 和显式面积，以及面积总和，统一转为 m²。面积采用 `Qto_SpaceBaseQuantities.NetFloorArea`，缺少时采用 `GrossFloorArea`。缺面积会报错，不从网格猜面积。

随包 `resources/Two-Zone-IFC4.ifc` 是由 IfcOpenShell 0.8.3.post2 写入的 IFC4 离线夹具，包含两个空间，显式面积为 48 m² 和 144 m²。组件对夹具独立重读并核对总面积 192 m²。夹具材料作者为本组件。IfcOpenShell 采用 LGPL-3.0-or-later，随安装 wheel 提供其版权文本。
