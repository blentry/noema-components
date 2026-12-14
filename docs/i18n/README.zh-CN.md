<p align="center"><img src="../../docs/assets/noema.svg" width="76" height="76" alt=""></p>

<h1 align="center">Noema Components</h1>

<p align="center"><strong>NOEMA</strong> &nbsp;·&nbsp; Nested, Ontology-guided Engineering Methods Architecture</p>
<p align="center"><samp>68 个组件 &nbsp; / &nbsp; 136 个固定案例 &nbsp; / &nbsp; 库格式 2</samp></p>
<p align="center"><a href="https://github.com/blentry/noema/blob/main/docs/i18n/README.zh-CN.md">核心</a> &nbsp; / &nbsp; <strong>组件库</strong> &nbsp; / &nbsp; <a href="https://github.com/blentry/noema-tui/blob/main/docs/i18n/README.zh-CN.md">终端查看器</a></p>

<p align="center">
  <a href="../../README.md">English</a> · <strong>简体中文</strong> · <a href="../../docs/i18n/README.zh-TW.md">繁體中文</a> · <a href="../../docs/i18n/README.ja.md">日本語</a> · <a href="../../docs/i18n/README.ko.md">한국어</a><br>
  <a href="../../docs/i18n/README.es.md">Español</a> · <a href="../../docs/i18n/README.fr.md">Français</a> · <a href="../../docs/i18n/README.de.md">Deutsch</a> · <a href="../../docs/i18n/README.pt-BR.md">Português</a> · <a href="../../docs/i18n/README.ru.md">Русский</a>
</p>

---

**可复用的工程方法、可执行的实现与独立的验证手段。**

这里是 Noema 官方本地组件库。每份修订说明所需输入、交付成果、适用假设和验证方法。克隆后，将服务指向仓库根目录即可检索。

## 快速开始

先安装核心。在包含 `noema/` 的父目录中执行以下命令。若服务已接入此库，无需重复注册。 [核心](https://github.com/blentry/noema/blob/main/docs/i18n/README.zh-CN.md)

```bash
git clone https://github.com/blentry/noema-components.git
codex mcp add noema -- "$PWD/noema/.venv/bin/noema-mcp" --library "$PWD/noema-components"
```

在工程目录中开启新的 Codex 会话，试着做一次对照。

> 用 Noema 比较同一行驶工况下，增加 500 W 附件负载前后的电池耗电量。还缺哪些车辆参数？

`explore` 会区分需要补充的事实与其他组件可以推导的输入。`discover` 展示结构契约和 `usage.examples`。用完整的材料 IRI 调用 `blob` 可取回样例，样例不会自动成为工程事实。 [行驶工况](../../authoring/transport/car-cycle-energy/)

> [!NOTE]
> 检索读取 `library.json` 和 `components/`。执行需要选定实现声明的运行环境。完整离线复验还需准备离线包。 [离线环境](../../docs/qualification/offline.md)

## 储能真的省钱吗？

这个仿真工况有一拍控制延迟，充电因此推迟到价格更高的时段。两种方案使用相同的馈线、负荷和结算价格，费用按计及限幅与线损后计费点的功率计算。

| 工况 | 启用储能 | 停用储能 | 节省金额 |
| --- | ---: | ---: | ---: |
| [`half-hour-delay-capability-energy-guard`](../../authoring/earth/storage-inverter-grid/cases.json) | 124.50 | 60.50 | **−64.00** |

在这个工况中，启用储能反而多花了约 64 个计价单位。这里只计算电量电费，未计入投资、退化和需量费用。

[启用储能](../../authoring/earth/storage-inverter-grid/) · [停用储能](../../authoring/earth/storage-disabled-baseline/) · [储能费用对照](../../authoring/earth/storage-economic-comparison/) · [预算核查](../../authoring/earth/storage-cost-ceiling/)

## 跨领域复用

| 案例 | 需要重新核查的条件 |
| --- | --- |
| [公路与铁路](../../authoring/transport/longitudinal-balance/) | 恒质量条件下，同一受力平衡关系既可求力，也可反求加速度。持续卸料需要不同的模型。 |
| [科学仪器](../../authoring/integration/scientific-instrument/) | 沿用拟合模型前，先核对传感器身份、观测时窗与校准量程。 |
| [热泵](../../authoring/building/boptest-building-energy-closed-loop/) | 在相同的天气与时钟条件下，比较能耗和舒适度。 |
| [水量分配](../../authoring/earth/water-exchange-certificate/) | 一个反例足以否定整个价格区间内始终最优，实际单价仍可未知。 |
| [运动控制](../../authoring/motion/motion-verify/USAGE.md) | 用同一控制器回放所有指定装置工况，独立核查负载侧响应。 |
| [整批排产](../../authoring/earth/factory-batch-model/) | 复用配水所用的线性求解与证明方法。只有成本必为整数时，才能把下界向上取整。 |

## 核查证据

在仓库根目录列出资格分组和案例标识，无需启动求解器。

```bash
python3 -I tools/verify_publication.py . --schedule
```

[library.json](../../library.json) · [freeze.json](../../docs/qualification/freeze.json) · [案例索引](../../docs/qualification/basis.md) · [离线环境](../../docs/qualification/offline.md)

`spec.json` 声明方法，`cases.json` 固定样例，`check.py` 核查运行，`oracle.py` 对照参考。下列研究展示了实际调用、复用成果和证据。

[储能费用对照](../../tools/campaign/natural_studies.py) · [水量分配](../../tools/campaign/water_study.py) · [整批排产](../../tools/campaign/factory_study.py) · [热泵](../../tools/compare_policies.py) · [运动控制](../../tools/motion_study.py) · [成品交付](../../tools/accept_products.py)

需要独立使用、替换或验证时，再将方法拆开。`publish` 登记工程修订，`admit` 在比较已有知识后单独记录收录决定。 [组件作者指南](../../tools/campaign/README.md)

[架构](https://github.com/blentry/noema/blob/main/docs/architecture/README.md) · [MCP 接口](https://github.com/blentry/noema/blob/main/docs/architecture/local-interfaces.md) · [组件作者指南](https://github.com/blentry/noema/blob/main/docs/architecture/knowledge-and-reuse.md) · [证据与判断](https://github.com/blentry/noema/blob/main/docs/architecture/evidence-and-assessment.md)
