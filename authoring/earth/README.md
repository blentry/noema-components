# 能源、环境与地理信息

PGLib 电网、MODFLOW 输入和 Natural Earth 空间数据按组件固定。运行环境分别由 opf、grid、gis 和原生求解器提供。版本、参考量和覆盖范围见[资格依据](../../docs/qualification/basis.md)。

## 复现

按[离线说明](../../docs/qualification/offline.md)完成运行。`results/earth/` 包含本组的逐案例交付和证据，`products/france.gpkg` 是从投影结果按摘要还原的 GeoPackage。`regressions/` 记录独立测试。

## 功率方向与单位

电池向交流母线放电时有功为正。逆变器与 pandapower 静态发电机均以向电网注入有功、无功为正。组件在网络接口把 kW、kvar 换算成 MW、Mvar，并逐项核对计划值与网络输入。任一功率方向接反都要拒绝，即使修改后的网络仍可满足自身的功率平衡。

## 储能经济对照

问“启用储能后省了多少电费”时，看的是**送端电表**，不是调度优化器的目标值。送端 `grid_p_mw` 正购负售，已含线损。只给一份 `StorageInverterACGridIntegrationRequest`，要求 `StorageGridCostComparison`，同时交付 `StorageControlledGridExchange` 和 `StorageDisabledGridExchange` 以备改价。概念前缀均为 `urn:noema:concept:`。

- `storage-inverter-grid` 仍可单独求运行窗口。它还公开实际受控轨迹和调度时采用的电价。
- `storage-disabled-baseline` 沿用同一馈线和实际负荷，把储能有功、无功均设为零，独立调用交流潮流。用两母线电压平方的高压根核对结果，见[线路方程](storage-inverter-grid/README.md)。
- `storage-economic-comparison` 接收 `active`、`baseline` 和一张 `request` 电价表。网络、负荷、接入点和区间边界须相同。每段费用为 `grid_p_mw × 1000 × 区间秒数 / 3600 × 单价`，负功率用售电价。节省额为停用费用减受控费用；电费差不等于项目收益，运行判定仍单列。

`half-hour-delay-capability-energy-guard` 中，计划费用为 -12.5。晚一拍执行、限幅且计入线损后，实际费用约 124.501595，停用基线约 60.500208，反而多花约 64.001387。购价改为 `[100, 1, 1]`、售电价改为 `[80, 0, 0]` 时，问题有两种含义：

| 问题 | 新目标供应 | 应重算 | 受控费用约值 |
| --- | --- | --- | ---: |
| 原运行记录按新价结算 | 按 `execution` 和 `key` 引用两条已交付轨迹，另给新电价表 | 比较 | 51.250188 |
| 事先知道新价再调度 | 给原工况改调度电价，只引用停用基线 | 联合运行和比较 | 51.000186 |

两种问法的停用费用都约为 51.000175。第二种情况下，电池不再搬移有功能量，但延迟的无功指令仍影响线损。负荷、拓扑或时段改变时不能沿用原基线。

从组件仓根目录运行 `../noema/.venv/bin/python -B tools/campaign/natural_studies.py "$project" "$library"`。使用新工程、已收录组件的库，以及包含 `grid` 的 `NOEMA_RUNTIME`。脚本不发布组件；逐题保存目标、提案、计划和执行到 `natural/`，汇总到 `natural.json`。同一脚本还验证[跨时窗仪器回放](../integration/scientific-instrument/README.md)。
