# 覆盖矩阵

## 领域路线

| 路线 | 主要对象 | 典型交付物 | 主要外部后端 | 相关组合 |
|---|---|---|---|---|
| 通用工程系统 | 任何有边界、接口和验收条件的系统 | 系统边界、架构、验证矩阵、发布包 | SysML v2、Capella、OpenMBEE | 全部 |
| [机电与信息物理系统](components/route-02-mechatronic-cyberphysical-system.md) | 传感、执行、控制和物理装置 | 植物模型、控制方案、闭环验证 | OpenModelica、FMI、FMPy、OpenMDAO | 工业智能设备、科学仪器 |
| [电子产品与 PCB](components/route-03-electronics-and-pcb.md) | 原理图、板级接口、信号和电源 | 可制造设计、规则检查、测试计划 | KiCad、ngspice、FreeCAD | 医疗设备、能源设备 |
| [数字芯片与物理实现](components/route-04-digital-chip-implementation.md) | RTL、逻辑综合、布局布线 | 网表、时序报告、物理实现证据 | Yosys、OpenROAD、OpenLane | 科学仪器、工业控制 |
| [工业控制设备](components/route-05-industrial-control-device.md) | 过程控制、状态、报警和安全 | 控制逻辑、状态机、仿真和调试包 | OpenPLC、OpenModelica、FMI | 工业智能设备、能源设备 |
| 结构、流体、热和多物理场 | 结构、流体、热、耦合系统 | 参数化模型、场结果、收敛和不确定度报告 | FreeCAD、Gmsh、OpenFOAM、NGSolve、Nutils | 设备、建筑、交通工具 |
| [电网、储能与能源设备](components/route-07-grid-storage-energy.md) | 发电、储能、负荷和电网约束 | 调度、潮流、保护和运行边界 | pandapower、PyPSA、EnergyPlus、OR-Tools | 建筑能源、工业智能设备 |
| [建筑与基础设施](components/route-08-building-infrastructure.md) | 建筑、场地、管网和运行系统 | BIM 协同模型、能耗和维护方案 | IfcOpenShell、IfcTester、EnergyPlus、QGIS | 建筑能源、交通工具 |
| [汽车、铁路、民航、航天与船舶](components/route-09-vehicles-aircraft-spacecraft-vessels.md) | 复杂移动系统及其任务环境 | 任务场景、系统分解、仿真和资格证据 | OpenModelica、FMI、OpenMDAO、QGIS | 工业控制、科学仪器 |
| [医疗、制药、食品与消费化学品](components/route-10-health-pharma-food-chemicals.md) | 产品、工艺、风险和批次 | 工艺窗口、质量属性、验证和放行包 | SciPy、R、OpenFOAM、QGIS | 医疗设备、环境资源 |
| [环境、农业、资源与地理信息](components/route-11-environment-agriculture-geospatial.md) | 空间对象、观测、资源和干预 | 地理数据链、采样设计、预测和决策包 | QGIS、GDAL、PDAL、R、SciPy | 建筑能源、能源设备 |
| [软件、AI、数据与数字服务](components/route-12-software-ai-data-service.md) | 软件系统、数据产品和模型服务 | 需求、架构、测试、发布和监测包 | Python、SciPy、R、StrictDoc、Doorstop | 全部 |

## 跨领域组合

| 组合 | 需要连接的路线 | 需要特别验证的接口 |
|---|---|---|
| 工业智能设备 | 机电、工业控制、软件、结构与能源 | 物理量单位、时序、状态和故障安全 |
| 储能与电网设备 | 机电、能源、控制、热和软件 | 功率方向、时间尺度、热边界和调度约束 |
| 建筑能源系统 | 建筑、能源、环境、软件 | 空间拓扑、天气数据、占用模型和控制周期 |
| 医疗设备软件与硬件 | 电子、软件、控制、医疗和风险 | 诊断/控制边界、可追溯性、报警和验证范围 |
| 科学仪器 | 机电、电子、软件、数据和实验方法 | 校准、测量不确定度、样本链和数据溯源 |

## 覆盖标准

每条路线都必须包含以下节点或明确说明为什么不适用。

- 目标和边界
- 输入材料与假设
- 结构或过程分解
- 接口闭合
- 方案比较
- 可执行模型或构建计划
- 独立验证
- 运行或交付
- 证据包
- 变更、恢复和后续反馈

路线不要求每个节点都由单独组件完成。一个组件可以交付多个相关结果，但每个结果需要单独声明它的主张和证据。
