# 能源、环境与地理信息

PGLib 电网、MODFLOW 输入和 Natural Earth 空间数据按组件固定。运行环境分别由 opf、grid、gis 和原生求解器提供。版本、参考量和覆盖范围见[资格依据](../../docs/qualification/basis.md)。

## 复现

按[离线说明](../../docs/qualification/offline.md)完成运行。`results/earth/` 包含本组的逐案例交付和证据，`products/france.gpkg` 是从投影结果按摘要还原的 GeoPackage。`regressions/` 记录独立测试。

## 功率方向与单位

电池向交流母线放电时有功为正。逆变器与 pandapower 静态发电机均以向电网注入有功、无功为正。组件在网络接口把 kW、kvar 换算成 MW、Mvar，并逐项核对计划值与网络输入。任一功率方向接反都要拒绝，即使修改后的网络仍可满足自身的功率平衡。

## 储能经济对照

问“启用储能后省了多少电费”时，看的是**送端电表**，不是调度优化器的目标值。送端 `grid_p_mw` 正购负售，已含线损。首题只要求 `StorageGridCostComparison`。输入取自[联合运行案例](storage-inverter-grid/cases.json)：`request` 是设备及控制 `StorageEquipmentAndControl`，`inputs.feeder` 是馈线窗口 `StorageFeederWindow`，`inputs.dispatch_prices` 是调度价 `StorageDispatchPrices`。概念前缀均为 `urn:noema:concept:`。

- `storage-inverter-grid` 从馈线负荷得到调度的逐段净需求，公开实际受控轨迹和默认结算价。未指定结算价时用调度价；显式给出的 `GridIntervalEnergyTariff` 优先，包括继承的固定值。
- `storage-disabled-baseline` 沿用同一馈线和实际负荷，把储能有功、无功均设为零，独立调用交流潮流。用两母线电压平方的高压根核对结果，见[线路方程](storage-inverter-grid/README.md)。
- `storage-economic-comparison` 接收 `active`、`baseline` 和一张 `request` 电价表。网络、负荷、接入点和区间边界须相同。每段费用为 `grid_p_mw × 1000 × 区间秒数 / 3600 × 单价`，负功率用售电价。节省额为停用费用减受控费用；电费差不等于项目收益，运行判定仍单列。
- `storage-cost-ceiling` 从两条电表轨迹和费率独立复核账单后，判断未舍入的实际净费用是否不超过 `StorageCostCeiling.max_active_cost`。等号通过。超预算是有依据的否定判定，不能据此认定求解失败。

`half-hour-delay-capability-energy-guard` 中，计划费用为 -12.5。晚一拍执行、限幅且计入线损后，实际费用约 124.501595，停用基线约 60.500208，反而多花约 64.001387。连续修订时，每题用新的 `request`，以 `advance` 的 `base` 引用上一份回执。用 `change` 只提交下表中的新条件。增加预算判定时再给 `decide`、采信的方法修订和依据。

| 变化 | 新条件 | 应执行 | 应复用 |
| --- | --- | --- | --- |
| 改结算价 | 购价 `[100,1,1]`，售价 `[80,0,0]` | 比较 | 两条轨迹 |
| 重新调度 | 调度购价 `[90,2,2]`，售价 `[75,0,0]` | 联合运行和比较 | 停用基线 |
| 改负荷 | 馈线有功 `[0.002,0.001,0.001]` MW | 两条轨迹和比较 | 无旧轨迹 |
| 加判据 | 预算 102，询问是否符合上限 | 预算核验 | 上一题账单 |

前两次修订的停用费用都约为 51.000175，实际费用分别约为 51.250188 和 51.000186。第二次调度的购售价刻意不同于结算价，电池不再搬移有功能量，但延迟的无功指令仍影响线损。负荷、拓扑或时段改变时不能沿用原基线。

从组件仓根目录运行 `../noema/.venv/bin/python -B tools/campaign/natural_studies.py "$project" "$library"`。使用新工程、已收录组件的库，以及包含 `grid` 的 `NOEMA_RUNTIME`。脚本不发布组件；逐题保存目标、提案、计划和执行到 `natural/`，汇总到 `natural.json`。同一脚本还验证[跨时窗仪器回放](../integration/scientific-instrument/README.md)。
