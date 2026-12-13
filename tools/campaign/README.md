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

在普通工程中，先用 `blob` 固定源码，`execution` 填 `mode: "bound"`、`source: "urn:noema:blob:" + ref`、`function` 及可选的 `parameters`。核查函数按同一契约填在 `execution.checker`。函数接收具名输入和参数，返回具名输出；检查器收到输入与主输出，返回布尔判断。把草稿的 `document` 交给 `publish(kind="knowledge", ...)` 即可在工程内使用。

库内批次另需 `key`、`group`、领域依据、资源、回归与资格配置。`dependencies` 以声明键指向精确修订图；`calls` 指定固定调用，`imports` 选择上游 `exports` 中的材料组。`delivery` 单独标明可取出的入口、函数、许可证、环境、文件和依赖组。进程型组件用 `request` 和 `report` 作为主端口，额外输入按本地端口名传给 `run`。资格和运行检查器都收到 `request`、`result` 及额外具名输入。

`cases.json` 每例用 `request` 和可选 `parameters` 确定主输入，其他端口的值放在 `inputs`，如[科学仪器的固定输入](../../authoring/integration/scientific-instrument/cases.json)。`expected` 固定独立对照，`basis` 说明依据。冻结记录 `cases[].input`、`cases[].reference` 固定主输入与对照的摘要；若有额外输入，`cases[].inputs` 分别固定其摘要，运行回执以 `inputs_sha256` 记录同名摘要。批次目标只要求主结果，资格用例同时引用公开投影。

## 比较候选

```sh
py=../noema/.venv/bin/python
stage=$(mktemp -d)
"$py" -B tools/campaign/review.py "$stage/comparison.json"
```

末尾可加一份格式 2 的只读参考库路径，例如 `.`。报告按声明键列出草稿摘要、作者决定、候选和未覆盖项 `missing`。同批草稿双向可见，不受收录顺序影响。出现漏项时命令写出报告并失败。核对候选的接口、证据和适用范围，将比较过的 `{component, graph}` 记入 `compared`。`decision` 必须写明 `author`、`choice`、`reason`、`boundary` 和 `evidence_limits`。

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
"$py" -B tools/accept_products.py "$stage/products" --library "$stage/library"
```
