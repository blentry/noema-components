# 批次操作

从组件库根目录运行。`py` 指向已安装同批核心和 MCP 依赖的 Python。工程、报告和暂存库都放在检出目录之外。

## 写声明

每份 `spec.json` 的 `component` 是稳定 IRI，修订图为 `component:version`。核心 `draft-component` 接受 `spec`，生成 `document`、`component` 和 `graph`。例如，下面的工程草稿只分解目标，还没有执行入口：

```json
{
  "component": "urn:example:compare",
  "version": "1",
  "scope": "同一计价区间和货币",
  "promise": "给出两个方案的费用差",
  "verification": "按相同时间窗逐项核对账单，再验证差额",
  "inputs": [
    {"name": "actual", "concept": "urn:example:Bill"},
    {"name": "baseline", "concept": "urn:example:Bill"}
  ],
  "outputs": [{"name": "difference", "concept": "urn:example:Difference"}]
}
```

同方向的端口名必须唯一。`fields` 为对象内部的字段约束，例如 `{"pointer":"/value/distance_km","unitCode":"km","valueType":"number"}`。`projectFrom` 引用主输出名，配合 `pointer` 把一个字段公开为独立端口，函数只需返回主输出。`sameSourceAs`、`differentFromPort` 引用同方向的另一个端口名。`requireActivity`、`requiredComponent` 和 `requiredGraph` 限定交付的来源，不能用固定值冒充活动。

在普通工程中，先用 `blob` 固定源码，`execution` 填 `mode: "bound"`、`source`、`function` 及可选的 `parameters`。`source` 直接取 `blob(file=...)` 返回的 `ref`，包括 `urn:noema:blob:sha256:` 前缀。核查函数按同一契约填在 `execution.checker`。函数接收具名输入和参数，返回具名输出。检查器收到输入与主输出，返回布尔判断。把草稿的 `document` 交给 `publish(kind="knowledge", ...)` 即可在工程内使用。

### 声明使用方式

批次中每个输入和输出端口都写 `schema`，使用 JSON Schema 2020-12。`description` 给读者填写依据，`properties`、`required`、`items`、数值边界等约束具体 JSON。保留 `fields` 的语义声明，避免重复维护结构类型和闭区间界限。`usage.examples` 来自 `cases.json` 中的固定输入及依据，返回材料 IRI。校验器不会填入样例或应用 `default` 注解。

独用的结构直接写在端口上。共用结构写成 `tools/campaign/schemas/*.json` 或组件目录内 `schemas/*.json`，端口仅写 `"schema": {"$ref": "urn:noema:blob:sha256:完整摘要"}`，摘要按文件原始字节计算。`catalog.load` 核对后展开，组件图的 `usesSource` 固定原始字节，端口 `schema` 内联固定内容。单份结构可用 `#/$defs/...`。参考[有界线性规划](schemas/FiniteLinearProgram.json)以及[控制请求](schemas/HeatPumpControlRequest.json)。

库内批次另需 `key`、`group`、领域依据、资源、回归与资格配置。`dependencies` 以声明键指向精确修订图；`calls` 指定固定调用，`imports` 选择上游 `exports` 中的材料组。`delivery` 单独标明可取出的入口、函数、许可证、环境、文件和依赖组。进程型组件用 `request` 和 `report` 作为主端口，额外输入按本地端口名传给 `run`。资格和运行检查器都收到 `request`、`result` 及额外具名输入。

### 声明执行影响

本批每份声明都用顶层 `effect` 标明整个流程的影响。核心把它编译为组件上的 `n:effect` 字符串。运行检查和资格比对分别声明。进程型用 `execution.checkerEffect`、`qualification.effect`，绑定函数型用 `execution.checker.effect`、`qualification.checker.effect`。批次拒绝低报子调用或检查的影响。

| 值 | 本批适用范围 |
| --- | --- |
| `pure` | 按给定数据和固定材料计算。允许在临时目录中运行求解器、构建数据文件和返回结果。 |
| `read` | 从调用方指定的位置读文件。两项 IFC 流程及其运行检查会打开 `ifc_path`。 |
| `external` | 涉及外部交接、启动本地监听服务或运行用户提供的程序。离线应用构建及独立试运行检查均按此声明。 |
| `delegated` | 通用 Python 进程运行器。调用它的 `Invoke` 固定 `delegatedSource` 为待执行 `run.py` 的内容 IRI，并声明该任务的实际影响。 |

进程任务通常沿用组件的 `effect`。若外层另有操作，用 `execution.effect` 指明实际委托的工作。例如 `engineering-study` 的澄清需要作者答复，交给运行器的方案比较为 `pure`。普通嵌入调用按被调用修订的 `effect` 生成，准备与解包代码只做输入转换。

`cases.json` 每例用 `request` 和可选 `parameters` 确定主输入，其他端口的值放在 `inputs`，如[科学仪器的固定输入](../../authoring/integration/scientific-instrument/cases.json)。`expected` 固定独立对照，`basis` 说明依据。冻结记录 `cases[].input`、`cases[].reference` 固定主输入与对照的摘要；若有额外输入，`cases[].inputs` 分别固定其摘要，运行回执以 `inputs_sha256` 记录同名摘要。批次目标只要求主结果，资格用例同时引用公开投影。

输入端口 `preferGiven: true` 表示优先使用目标显式给出的供应，如独立结算价。若未给出，来自上游的默认值可参与接线。`assertions` 可选，原样交给核心 `draft-component`。例如[预算核验](../../authoring/earth/storage-cost-ceiling/spec.json)以 `arguments` 把账单和预算映射到具名端口，用 `relation`、`scope` 标识问题，用 `output` 和 `pointer` 指向 `{verdict, basis}`。只有本次调用的检查器通过，才可用该输出支持判定。`fail` 可以是验证通过的否定答案。

[有界线性证明](../../authoring/earth/finite-linear-proof/)在可行与最优断言中使用 `"candidate": {"port":"candidate","pointer":"/point"}`。补充反例时，模型和候选点保持原样，原命题可以获得新的否定证据。检查器仍收到整份候选材料，成本和松弛下界仍以整份候选为参数。

## 比较候选

```sh
py=../noema/.venv/bin/python
stage=$(mktemp -d)
"$py" -B tools/campaign/review.py "$stage/comparison.json"
```

末尾可加一份格式 2 的只读参考库路径，例如 `.`。报告按声明键列出草稿摘要、作者决定、候选和未覆盖项 `missing`。同一阶段的草稿双向可见，后续阶段只向前比较。`catalog.COHORTS` 固定揭题顺序，基础 63 项为阶段 0，其后依次为直线台及共用方法、旋转台、柔性装置。收录按同一顺序及各自依赖排序。出现漏项时命令写出报告并失败。核对候选的接口、证据和适用范围，将比较过的 `{component, graph}` 记入 `compared`。`decision` 必须写明 `author`、`choice`、`reason`、`boundary` 和 `evidence_limits`。

## 暂存收录

```sh
"$py" -B tools/campaign/qualify.py "$stage/project" "$stage/library" --publish --only-publish
```

首轮使用空库。末尾可列出一个或多个声明键，仅处理选中项及其递归依赖。工具先对本批和目标库做交叉检查，生成 `project/review.json`。`--publish` 包含依次执行的三步：

1. `publish(kind="knowledge", document=...)` 登记到工程，不写库。
2. `admit(graph=..., preview=true)` 取得实际候选和本次 `review`，核对 `compared`。
3. `admit(graph=..., review=..., decision=...)` 收录。`library.json` 在图条目上单列 `admission`，不改写已登记的图。回执分别记录图摘要 `digest` 与审查记录摘要 `admission_digest`。

`project/freeze.json` 固定草稿和案例，`project/receipts/` 保存实际回执。`--only-publish` 跳过运行，回执中已运行案例数为零。

若某项收录失败，检查 `project/errors/`；已登记的修订不可改写。修复运行环境后可用同一批内容重试。若修改了已登记内容，需为有关修订及受影响的下游分配新版本并更新依赖，使用新的工程目录。

## 复验

在备好本地解释器和外部工具的环境中，用独立工程按冻结摘要运行。下面只验两条运输路线及依赖；去掉末尾两个键即验整批。

```sh
"$py" -B tools/campaign/qualify.py "$stage/check" "$stage/library" --lock "$stage/project/freeze.json" car-cycle-energy railway-running-time
"$py" -B tools/campaign/reimport.py "$stage/imports" "$stage/check"
"$py" -B tools/campaign/handoff.py "$stage/handoff" "$stage/library"
"$py" -B -m unittest discover -s tools/campaign -v
```

`check/evidence/` 只在本次执行和评估全部成功后导出。`reimport.py` 在新工程中跨会话导入两次。`handoff.py` 单独核对澄清请求、答复、重放和冲突拒绝，要求暂存库包含带澄清案例的修订。

另在已经安装对应领域运行环境、收录全部相关组件的库中，分别检查按目标组合和独立交付：

```sh
"$py" -B tools/campaign/natural_studies.py "$stage/studies" "$stage/library"
"$py" -B tools/campaign/water_study.py "$stage/water" "$stage/library"
"$py" -B tools/campaign/price_answers.py "$stage/water" "$stage/library"
"$py" -B tools/campaign/factory_study.py "$stage/factory" "$stage/library"
"$py" -B tools/accept_products.py "$stage/products" --library "$stage/library"
```

储能与仪器、配水、工厂分别在空工程中通过 `advance` 提交 11、12、2 个问题。用稳定的 `request` 标识一次提问，首题用 `given` 提交已知值，`want` 指定最终交付或用 `decide` 提问。采信专业方法时给 `adopt` 及逐条 `adoption_basis`。后续用 `base` 引用上次回执，`change` 只列变化的输入，判据变化时另给 `decide`。核心决定需要哪些调用以及能沿用哪些结果。

配水完成后，`price_answers.py` 在同一工程向 `mixed` 的阈值问题分别提交作者肯定、AI 有条件肯定和作者否定三个独立分支。`observations[].question` 使用原回执给出的 `questions[].id`。执行和补交使用同一套核验规则。原问题与各分支的证据分别保留。

在 `natural/`、`water/`、`factory/` 下，每题保留 `request.json`、`advance.json` 以及 `inspect(receipt=..., view="records")` 的原始 `records.json`。分拆出的草稿、提案、计划、执行和另行读取的 `plan-graph.json` 支持逐项核对。`reused` 由已执行计划的 `stageInput` 还原。`evidence/` 是以本题回执为根的离线包，`export.json` 记录导出范围。四个 `cold-*` 对照分别在独立工程和存储中从头重算，核对两条轨迹、费率、逐拍金额、总额及适用的预算判定。

`advance` 的 `proposals`、`plans`、`executions` 为有序 IRI 数组。`inspect` 的 `records` 视图保留 `request`、初始 `draft` 和逐轮 `rounds`。原 25 题核对单轮完成，汇总文件从 `rounds[0]` 提取 `proposal`、`plan`、`execution` 单个引用。多轮问题按各轮的真实关联核查。

`accept_products.py` 另行核对固定的交付实现和两种策略。两份闭环计划在同一初始条件下分别核查，再各自运行。退出 MCP 后复验离线程序和两份完整反馈轨迹。
