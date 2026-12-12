# 能源、环境与地理信息

PGLib 电网、MODFLOW 输入和 Natural Earth 空间数据按组件固定。运行环境分别由 opf、grid、gis 和原生求解器提供。版本、参考量和覆盖范围见[资格依据](../../docs/qualification/basis.md)。

## 复现

按[离线说明](../../docs/qualification/offline.md)完成运行。`results/earth/` 包含本组的逐案例交付和证据，`products/france.gpkg` 是从投影结果按摘要还原的 GeoPackage。`regressions/` 记录独立测试。

## 功率方向与单位

电池向交流母线放电时有功为正。逆变器与 pandapower 静态发电机均以向电网注入有功、无功为正。组件在网络接口把 kW、kvar 换算成 MW、Mvar，并逐项核对计划值与网络输入。任一功率方向接反都要拒绝，即使修改后的网络仍可满足自身的功率平衡。
