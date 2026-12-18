<p align="center"><img src="../assets/noema.svg" width="76" height="76" alt="Noema logo"></p>

<h1 align="center">Noema Components</h1>

<p align="center"><strong>NOEMA</strong> &nbsp;·&nbsp; Nested, Ontology-guided Engineering Methods Architecture</p>
<p align="center"><samp>显式工程过程 &nbsp; / &nbsp; 81</samp></p>
<p align="center"><a href="https://github.com/blentry/noema/blob/main/docs/i18n/README.zh-CN.md">核心</a> &nbsp; / &nbsp; <strong>组件库</strong> &nbsp; / &nbsp; <a href="https://github.com/blentry/noema-tui/blob/main/docs/i18n/README.zh-CN.md">终端查看器</a></p>

<p align="center">
  <a href="../../README.md">English</a> · <strong>简体中文</strong> · <a href="README.zh-TW.md">繁體中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a><br>
  <a href="README.es.md">Español</a> · <a href="README.fr.md">Français</a> · <a href="README.de.md">Deutsch</a> · <a href="README.pt-BR.md">Português</a> · <a href="README.ru.md">Русский</a>
</p>

---

**带有代码、材料和核查方法的可复用工程过程。**

这个可选库包含 81 个条目、154 个已声明案例，分别为 69 个领域组件及 138 个案例、8 个无独立案例的研究定义，以及 4 个普通方法及 16 个案例。每份 `noema.component/1` 定义明确输入、输出、步骤、案例与主张。发现候选后，由作者或外部 AI 选择根组件和调用方法。

领域包括交通、储能与水分配、建筑、动控、测量、制造、数值场和数字工具链。求解器是普通组件，组合研究显式声明其调用与核查。

从 `discover` 结果中选取 `id` 和 `revision`，将二者作为 `arguments.component`，通过 `operate` 调用 `operation="qualify"`。用每个案例返回的 `run` ID 调用 `inspect`，核对事件、检查结果和运行环境。

## 本地使用

先安装核心，再从包含 `noema/` 的目录运行下列命令。

```bash
git clone https://github.com/blentry/noema-components.git
mkdir -p example-project
noema/.venv/bin/noema open_project --project-root "$PWD/example-project" <<<'{"libraries":["noema-components"]}'
noema/.venv/bin/noema discover --project-root "$PWD/example-project" <<<'{"query":"longitudinal"}'
```

五个入口为 `open_project`、`discover`、`advance`、`inspect`、`operate`。`advance` 的 `action` 是 `start`、`resume` 或 `revise`，`mode` 是 `preview` 或 `run`。

`discover` 用 `offset` 和 `limit` 返回确定性排序的精简 `components`、`leads` 数组，分页信息位于 `pages`。可选 `metadata.aliases` 提供多语言检索词。明确选择后，用 `inspect(component=ref, libraries=[...])` 读取完整定义、有类型的 IR 和素材；组件、运行、操作三种检查互斥。 每页最多 100 项。`match` 解释规范化查询、参与匹配的描述字段、排序等级及精确概念或关系过滤。

`advance` 默认返回精简展示与完整记录的指针，小型标量可附原值，不静默截断值。`detail=true` 返回完整规范结果，展示选项不计入幂等摘要。预览采用运行时的绑定和控制语义，不执行科学计算，也不更改答案、缓存或材料状态；缺失输入与选择、延后计算结果、错误分别呈现。仅所选分支按需消费输入，显式无效值报错，`None` 是须通过模式校验的已提供值。

类型化方法映射采用 `{"inputs":{slot:offered},"outputs":{slot:offered}}`，同名补全后必须为完整双射，不推断单位或协议转换。`extract` 默认以 `invocation="root"` 选择实际完成的帧，也可选择已记录的嵌套调用，递归固定动态选择与来源。开放输入同时移除默认值及其来源。 `open_methods` 使用精确局部路径，可含嵌套调用路径，不接受数字序号。

评估范围为生命周期核验与同源普通代码成本审计，不包含付费模型研究，也不据此宣称人或 AI 的效率提升。

过程状态与主张结论分别记录。结论可为 `pass`、`fail`、`conditional`、`unknown` 或 `conflict`。选择答案记录方法选择，事实、假设与证据保留各自的来源和条件。

`operate` 提供 `define`、`qualify`、`publish`、`extract`、`deliver`、`export_bundle`、`import_bundle`、`material`、`configure_runtime`、`inspect_lead`、`select_lead`、`impact`、`withdraw`、`restore`、`withdrawals`、`delivery_records` 和 `recheck`。交付物须保留依赖许可证和来源署名。

`operate` 的 `inspect_lead` 读取已选来源，`select_lead` 按 `reference`、`method` 或 `evidence` 用途明确取用，`recheck` 不执行科学代码而复核已记录证据。`impact` 定位精确引用但不作判断。`withdraw` 与 `restore` 将撤回和恢复追加到 workspace 历史，不修改原始判定。

## 继续阅读

[跨工程复用样板](../../examples/accumulation/README.md)：比较转子、加热和双水箱工程中普通文件、方法包和直接编程三种路径。样板与正式库分开。

[English](../../README.md) · [Qualification](../qualification/basis.md) · [Offline runtime](../qualification/offline.md) · [Core](https://github.com/blentry/noema)
