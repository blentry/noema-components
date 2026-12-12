# 公开依据与可替换后端

这些来源用来约束候选设计的语义、生命周期、模型接口和验证方法。它们不会直接决定 Noema 的组件目录。

## 系统工程与模型

- OMG SysML v2、KerML 和 API/Services 用于模型语义、系统结构、行为、需求和分析/验证案例的互操作边界。<https://www.omg.org/sysml/>
- NASA Systems Engineering Handbook 用于生命周期、技术过程、系统分析、集成和验证节点的案例依据。<https://www.nasa.gov/reference/systems-engineering-handbook/>
- Arcadia 与 Capella 用于功能分析、逻辑架构、物理架构和逐层转换的路线参考。<https://www.eclipse.org/capella/>
- ISO/IEC/IEEE 15288 和 12207 用于系统与软件生命周期过程的对照检查。<https://www.iso.org/standard/81702.html>

## 分析、仿真与优化

- FMI 与 FMPy 用于不同仿真工具之间的模型交换和联合仿真边界。<https://fmi-standard.org/>
- OpenModelica 用于方程模型、动态仿真和控制系统原型。<https://openmodelica.org/>
- OpenMDAO 用于多学科分析与优化的变量、约束、驱动器和耦合关系。<https://openmdao.org/>
- OpenFOAM、NGSolve、Nutils 和 Gmsh 用于场问题、网格、边界条件、离散和收敛研究。<https://www.openfoam.com/> <https://ngsolve.org/> <https://nutils.org/> <https://gmsh.info/>
- EnergyPlus 用于建筑能耗和 HVAC 运行模型。<https://energyplus.net/>
- pandapower 与 PyPSA 用于电网潮流、优化和能源系统研究。<https://www.pandapower.org/> <https://pypsa.org/>

## 设计、制造与基础设施

- KiCad 用于电子原理图、PCB、规则检查和制造文件。<https://www.kicad.org/>
- FreeCAD 用于参数化几何、装配和可交换几何材料。<https://www.freecad.org/>
- OpenROAD 用于数字芯片物理实现自动化流程。<https://theopenroadproject.org/>
- IfcOpenShell 与 IfcTester 用于 IFC 模型读写、规则检查和建筑信息交付。<https://ifcopenshell.org/>
- GDAL、PDAL 和 QGIS 用于地理数据转换、点云处理、空间分析和地图交付。<https://gdal.org/> <https://pdal.io/> <https://qgis.org/>

## 数据、验证与证据

- SciPy 和 R 用于统计、数值分析、拟合、不确定度和独立参考计算。<https://scipy.org/> <https://www.r-project.org/>
- OR-Tools 用于约束规划、排程、分配和组合优化。<https://developers.google.com/optimization>
- StrictDoc、Doorstop 和 ReqIF 用于需求、追踪关系和文档交换的参考。<https://strictdoc.readthedocs.io/> <https://github.com/doorstop-dev/doorstop> <https://www.omg.org/reqif/>
- W3C PROV-O 用于运行、材料、实体和生成结果之间的溯源关系。<https://www.w3.org/TR/prov-o/>
- W3C SHACL 用于发布前的结构约束。<https://www.w3.org/TR/shacl/>

## 选择原则

优先选择有公开规范、可离线运行、能导出机器可读材料、具有多个真实案例并且允许替换后端的方案。来源只支持它明确覆盖的内容。来源之间的差异保留在候选设计的边界和证据限制中。
