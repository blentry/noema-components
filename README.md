<h1 align="center">Noema Components</h1>

<p align="center"><strong>Noema 官方组件库</strong> · 56 个组件 · 113 个固定案例</p>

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

本例中，启用储能反而多花了约 64 个计价单位。这个结论只涉及该模拟工况的能量电费，不含投资、退化或需量费。若只换结算价，可以复用两条轨迹；若要按新电价重新调度，则需重算受影响的轨迹。

[受控运行](authoring/earth/storage-inverter-grid/) · [停用基线](authoring/earth/storage-disabled-baseline/) · [费用比较](authoring/earth/storage-economic-comparison/) · [组合验收脚本](tools/campaign/natural_studies.py)

### 其他复用方式

| 工程问题 | 复用的知识 | 需要重新核对的边界 |
| --- | --- | --- |
| 车辆和列车能共用受力模型吗？ | [纵向受力](authoring/transport/longitudinal-balance/)支持求力和反求加速度，也可交给 [Python 构建组件](authoring/core/python-offline-product/)生成离线程序 | 持续卸料超出恒质量假设 |
| 换一段观测数据，还能用原模型吗？ | [分窗校准](authoring/health/paqmon-holdout-calibration/)分别交付模型和观测，供[科学仪器](authoring/integration/scientific-instrument/)使用 | 传感器、时间窗、训练量程和系数协方差 |
| 热泵更换策略后是否仍然舒适？ | [闭环仿真](authoring/building/boptest-building-energy-closed-loop/)可接入[比例控制](authoring/building/heat-pump-control-policy/)或[阈值控制](authoring/building/heat-pump-threshold-policy/) | 在相同天气与时钟下分别检查反馈轨迹、耗电和舒适度 |

## 查证与复现

| 想查什么 | 从哪里开始 |
| --- | --- |
| 哪些修订已经收录？ | [库清单](library.json)记录图、材料摘要和独立的 `admission` 决定。当前批次采用组件修订 `3.0.0`、文件库格式 `2`。 |
| 某个结论能用到哪里？ | [逐项资格依据](docs/qualification/basis.md)按 12 条领域路线和 5 个跨领域组合列出输入、参考、容差与限制。 |
| 如何核对原始声明？ | [作者目录](authoring/)里的 `spec.json`、`cases.json`、`check.py` 与 `oracle.py` 分别给出声明、样例、运行检查和参考比对。 |
| 如何复验整批？ | [冻结清单](docs/qualification/freeze.json)固定本批材料与判据。[离线指南](docs/qualification/offline.md)说明如何重建环境、重放并审计。 |

在本仓库根目录查看分组和案例清单，不执行求解器：

```bash
python3 -I tools/verify_publication.py . --schedule
```

固定案例验证特定修订在给定条件下的表现。跨组件组合另由[储能与仪器验收](tools/campaign/natural_studies.py)和[离线程序与反馈策略验收](tools/accept_products.py)检查。

## 制作与收录

需要独立使用、替换、验证或组合时，再把一段工作拆成组件。通过 `draft-component` 起草声明，`publish` 登记到当前工程。准备共享时，用 `admit` 比较候选并记录作者决定。收录不改变知识修订的内容摘要。

[批次操作](tools/campaign/README.md) · [核心作者指南](https://github.com/blentry/noema/blob/main/docs/architecture/knowledge-and-reuse.md) · [候选路线研究](docs/research/process-component-review/README.md)
