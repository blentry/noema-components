<h1 align="center">Noema Components</h1>

<p align="center"><strong>Noema 官方组件库</strong> · 6.0 作者批次 · 68 个组件 · 136 个固定案例</p>

<p align="center">
  <a href="https://github.com/blentry/noema">核心</a> ·
  <strong>组件库</strong> ·
  <a href="https://github.com/blentry/noema-tui">终端查看器设计</a>
</p>

<p align="center">
  <a href="#接入本地库">接入本地库</a> ·
  <a href="#组合实例">组合实例</a> ·
  <a href="docs/qualification/basis.md">案例索引</a> ·
  <a href="docs/qualification/offline.md">离线复验</a> ·
  <a href="tools/campaign/README.md">制作与收录</a>
</p>

这里收录了可以直接用于工程的模型、求解方法、工具连接和独立检查。每份修订说明需要什么、交付什么，以及哪些结论有证据支持。克隆后，将 Noema 指向仓库根目录即可检索。

## 接入本地库

下面假设你已按[核心安装说明](https://github.com/blentry/noema#快速开始)准备好 `noema/.venv`，两个仓库位于同一父目录。在**父目录**中执行：

```bash
codex mcp add noema -- "$PWD/noema/.venv/bin/noema-mcp" --library "$PWD/noema-components"
```

如果已从核心仓接入这个库，无需再次注册。在任意工程目录启动新的 Codex 会话，试着问：

> 用 Noema 比较同一辆电动车在相同速度工况下，增加 500 W 附件负载前后的电池耗电量。先列出模型假设和还缺的车辆参数。

可以从[汽车循环工况能耗](authoring/transport/car-cycle-energy/)查看模型如何区分轮周机械功与电池净能量。

用 `discover` 查看候选的 `effect`、`usage.inputs` 和 `usage.outputs`，其中 `schema` 描述字段用途、必填项、数组和范围。`usage.examples` 列出固定案例的适用依据与各输入的完整材料 IRI，按需用 `blob(ref=...)` 取回。案例不会自动成为本次事实。`explore` 可用部分输入检查协议、真正缺少的条件和可推导结果，把确定的值交给 `advance` 才会执行。

> [!NOTE]
> 检索读取 [library.json](library.json) 和 [components/](components/)。计算还需要所选实现声明的解释器、求解器或原生工具。完整离线重放另需准备[离线包](docs/qualification/offline.md)。

## 组合实例

### 储能真的省钱吗？

在[半小时延迟案例](authoring/earth/storage-inverter-grid/cases.json)里，控制器晚一拍执行指令。原本计划在低价时段充电，实际却在高价时段充电。要比较费用，需要分别计算启用和停用储能时的送端功率，再按同一组买卖电价结算。

```mermaid
flowchart LR
    A[同一馈线与负荷] --> B[启用储能]
    A --> C[停用储能]
    B -->|计及延迟、限幅与线损| D[比较净购电费]
    C -->|计及线损| D
    E[同一结算电价] --> D
```

| 固定工况 | 启用储能 | 停用储能 | 节省额 |
| --- | ---: | ---: | ---: |
| `half-hour-delay-capability-energy-guard` | 124.50 | 60.50 | **−64.00** |

本例中，启用储能反而多花了约 64 个计价单位。这个结论只涉及该模拟工况的能量电费，不含投资、退化或需量费。

首题只问费用。随后通过 `advance` 引用上一份回执，只给变化的条件。换结算价时可复用两条轨迹，换调度价时可保留停用基线，改负荷时需重算两条轨迹，加预算上限时对已有账单做独立核验。脚本让核心选择可用的历史结果，每次都在另一空工程从头重算并比较，详见[储能经济对照](authoring/earth/README.md#储能经济对照)。

[受控运行](authoring/earth/storage-inverter-grid/) · [停用基线](authoring/earth/storage-disabled-baseline/) · [费用比较](authoring/earth/storage-economic-comparison/) · [预算复核](authoring/earth/storage-cost-ceiling/) · [组合验收脚本](tools/campaign/natural_studies.py)

### 其他复用方式

| 工程问题 | 复用的知识 | 需要重新核对的边界 |
| --- | --- | --- |
| 车辆和列车能共用受力模型吗？ | [纵向受力](authoring/transport/longitudinal-balance/)支持求力和反求加速度，也可交给 [Python 构建组件](authoring/core/python-offline-product/)生成离线程序 | 持续卸料超出恒质量假设 |
| 换一段观测数据，还能用原模型吗？ | [分窗校准](authoring/health/paqmon-holdout-calibration/)分别交付模型和观测，供[科学仪器](authoring/integration/scientific-instrument/)使用 | 传感器、时间窗、训练量程和系数协方差 |
| 热泵更换策略后是否仍然舒适？ | [闭环仿真](authoring/building/boptest-building-energy-closed-loop/)可接入[比例控制](authoring/building/heat-pump-control-policy/)或[阈值控制](authoring/building/heat-pump-threshold-policy/) | 在相同天气与时钟下分别检查反馈轨迹、耗电和舒适度 |
| 次日单价未定时，库水该留到哪一天？ | [两日供水](authoring/earth/water-horizon-model/)先给出[换水证书](authoring/earth/water-exchange-certificate/)，价格变化时据此核验 | 反例能否定全区间最优。对实际报价，可先核对它是否达到证书给出的阈值 |
| 更换运动装置要重做哪些工作？ | [直线、旋转和柔性装置](authoring/motion/)共用控制器设计、[程序回放与独立核验](authoring/motion/motion-verify/USAGE.md) | 各工况共用同一控制器。负载侧轨迹、扰动和采样约束需重新验证 |
| 订单多给一小时，最省钱的整批方案会变吗？ | [工厂模型](authoring/earth/factory-batch-model/)与配水共用[线性求解](authoring/earth/finite-linear-solve/)和[独立证明](authoring/earth/finite-linear-proof/) | 工时改变后要重求候选，只有整数成本才可将连续下界向上取整 |

## 查证与复现

| 想查什么 | 从哪里开始 |
| --- | --- |
| 哪些修订已经收录？ | 以[库清单](library.json)的图、材料摘要和独立的 `admission` 决定为准。文件库格式为 `2`。作者批次保留 `5.0.0` 的 63 个组件 IRI 和 129 个案例 ID。两组闭环案例更新策略修订与源码摘要，配水跨界案例新增阈值 3 的参考。另有 5 个运动组件和 7 个案例。`motion-verify` 的程序接口在 `6.0.1` 修订中交付，其余作者修订为 `6.0.0`。 |
| 某个结论能用到哪里？ | [逐项资格依据](docs/qualification/basis.md)按 12 条领域路线和 5 个跨领域组合列出输入、参考、容差与限制。 |
| 如何核对原始声明？ | [作者目录](authoring/)里的 `spec.json`、`cases.json`、`check.py` 与 `oracle.py` 分别给出声明、样例、运行检查和参考比对。 |
| 如何复验整批？ | [冻结清单](docs/qualification/freeze.json)固定本批材料与判据。[离线指南](docs/qualification/offline.md)说明如何重建环境、重放并审计。 |

在本仓库根目录查看分组和案例清单，不执行求解器：

```bash
python3 -I tools/verify_publication.py . --schedule
```

固定案例验证特定修订在给定条件下的表现。[储能与仪器](tools/campaign/natural_studies.py)、[配水](tools/campaign/water_study.py)、[整批订单](tools/campaign/factory_study.py)另用 25 个工程问题检查组合与改题，逐题导出回执、计划和证据。独立交付见[离线程序与反馈策略验收](tools/accept_products.py)。

[补交水价条件](tools/campaign/price_answers.py)、[热泵策略对照](tools/compare_policies.py)与[运动控制](tools/motion_study.py)分别核查问题分支、共用选择与跨装置迁移。

## 制作与收录

需要独立使用、替换、验证或组合时，再把一段工作拆成组件。通过 `draft-component` 起草声明，`publish` 登记到当前工程。准备共享时，用 `admit` 比较候选并记录作者决定。收录不改变知识修订的内容摘要。

[批次操作](tools/campaign/README.md) · [核心作者指南](https://github.com/blentry/noema/blob/main/docs/architecture/knowledge-and-reuse.md) · [候选路线研究](docs/research/process-component-review/README.md)
