# 离线重建与资格核验

## 从封好的包重放

在 Ubuntu 24.04 x86_64 上解包到常规 Linux 文件系统。宿主需要系统 Python 3.12、GNU tar、gzip、`unshare`、`bwrap` 和非特权用户命名空间。在含 `inventory.json` 的包根目录运行，输出目录须全新。默认并发为 2；上批四并发时热柱案例的 Python 子进程曾异常退出，原因未确定。

```bash
unshare -Urn /bin/true
bwrap --unshare-all --ro-bind / / /bin/true
/usr/bin/python3 -I replay.py . ../reproduction --jobs 2
```

也可按顺序分别追加 `--step build`、`--step cases`、`--step audit`，三次共用同一包和输出目录。失败时保留目录和各组日志，从头复测另选目录。仅完成构建或案例执行不代表通过验收。

完整重放结束后，可在包根独立复查。下列命令只读核对运行环境、分组、已导出的图和材料、重复导入记录、组合题、交接、成品和测试日志，并与 `audit.json` 比较。复查期间不会重新执行案例或导入工程。

```bash
/usr/bin/python3 -I replay.py . ../reproduction --step verify
```

每次入口重算 `inventory.json` 中所有文件的 SHA-256 并核对文件集合。原生层用 `unshare -Urn` 安装，其余执行在 `bwrap --unshare-all` 内进行，只开放本机回环。包只读挂到 `/kit`，输出挂到 `/runtime`。用 `core/` 及锁定工具重建内核 wheel，核对构建输入、各 Python 环境的安装记录和实际安装的核心文件。审计按本体锁校验各模块，按 `assessment.py` 的 `_RULE_FILES` 顺序重算判据摘要。OpenROAD、KLayout、SKY130hd 和 MODFLOW 使用独立的固定材料。

## 如何判断完整

`library/library.json`（格式 2）、`freeze.json` 和 `library/authoring/*/*/spec.json` 必须一一对应。每项修订为 `component:version`。`publish` 登记的图不含收录决定；`admit` 将实际候选、审阅摘要、作者五项决定和收录摘要置于库索引的 `admission`。审计重算两项摘要，核对决定及 `compared` 是否覆盖实际候选。导出的知识图按图用途、图摘要和声明逐项核对，不能拿工程内有图当成已收录的证据。

以声明的 `key`、`group` 和 `dependencies` 计算每组应跑的组件及全部上游，核对每个 `usesGraph` 指向的修订。只提供材料的上游也要在本组验收；同组多次使用同一修订只跑一套固定案例，跨组使用则各组都要出具证据。

- `results/组名/` 下的 `freeze.json`、`receipts/`、`materials/`、`artifacts/`、`export.json` 和 `evidence/` 分别记录条件、逐例回执、固定输入与参考、交付、导出汇总和证据包。`case_source` 固定就地 `cases.json` 的原始文件摘要。每例还要核对请求、独立参考、来源、容差、检查步骤和判断。准确再现预期的拒绝或未知也可以是通过的固定案例，边界见 `library/docs/qualification/basis.md`。
- `inputs`、`outputs` 是具名端口数组。主请求固定在 `案例-input.json`，其余材料在 `案例-input/端口名.json`。逐项核对冻结的 `input`、`inputs` 和回执 `request_sha256`、`inputs_sha256`。`projectFrom` 和 `pointer` 指定从主输出取值的位置。审计分别核对普通运行与资格计划的投影、实际值、传给检查器的全部端口、执行和判据摘要。`claim_results` 将每项主张关联到具体调用、检查事件、制件及来源，包含组件检查和资格复查，不能把两次检查当成两个独立案例。
- `regressions/` 保存组件测试日志，逐一对照 `authoring/` 的测试文件。`methods.log` 保存包内 `verification/tests/` 对已安装核心执行的专项测试，覆盖首次使用、开放提炼、有限工况、求解、核查方法的采用与撤回、测量边界、资格范围、证据独立性、命题证明、执行历史和委托。两类测试单独计数，出现跳过或缺组都不算通过。
- `handoff/handoff.json` 记录按声明的固定答复执行等待、错误请求、重启、答复、相同答复重放和冲突答复。真实会话证据单独留在研究包。
- `studies/natural.json` 记录 11 项自然组合与改题。储能依次初算、改结算价、改调度价、改负荷、判定账单是否超预算，分别调用 3、1、2、3、1 次。四次改题分别与无历史的完整冷算对照，核对账单的请求、两轨输入、结果与摘要。仪器先调校准和回放两项，再沿用模型换时窗，只调回放；超出适用范围应为 `unknown`。
- `water/water.json` 记录 12 项配水与线性证明、46 个判定。价格变化时复用首题的换水证书；首日已购买时回执改变可行集，重建证书。`mixed` 以反例否定全区间最优，实际点价下的最优性仍未知。`unproved` 只有可行点和成本，没有下界。两者 `accepted` 均为 `null`，不得当作已证明最优。点价明确且有反例的 `p2` 则已经回答了问题。
- `factory/factory.json` 记录 3 工时与 4 工时两题。按顺序调用整批建模、通用求解、通用证明，检查实际整批数量、成本、下界与证明依据。命题绑定不同模型，不能互换判断。
- `water/answers.json` 记录对同一价格问题的三次独立补答。作者确认达到临界价、AI 给出附条件的判断、作者确认低于临界价，分别产生 `pass`、`conditional`、`fail`。核对原命题、条件、回答者、证据包及未改变的全称反例。
- `comparison/preparations/` 固定受控读取的 IFC 文件、两策略的计划、运行与独立资格。`comparison/comparison/policies/` 对同一批已核查轨迹执行四次纯计算。电耗和占用期舒适偏差上限为 38.5 kWh 和 18 K·h。正常反馈仅阈值策略通过，时钟故障仅比例策略通过。在这两个策略中不存在同时满足两种工况的固定选择。按工况调整的结论依赖于选择前可观测工况。
- `motion/motion.json` 对应 A、B、C 和 C 上的两次反例。各 `product/` 有控制器、环境说明、模型、轨迹和独立复核程序。关闭服务后从副本用 `python3 -I -S -B verify.py` 回放。C 中再加参数 `incumbent`、`rigid` 分别复跑指定旧程序与 B 的实际程序。核对源码、控制律、轨迹、超调、调节时间、稳态误差与命令限幅。
- `motion/bench/manifest.json` 固定实际交付的 `motion-verify` 图、程序入口、环境、用法、许可和材料。`motion/programs.json` 记录机械计算环境中以 `bench(request)` 重放实际 `init/step` 程序得到的完整报告、模型和程序摘要。每组 3 个工况，5 组共 15 个。程序检查入口 `verify_program` 与矩阵控制律的外层检查入口 `check` 共用独立于矩阵指数计算的 RK4 参考。逐拍核对命令及负载位置，并核对每项指标和通过或失败的结论。数值比较采用绝对容差 `2e-9`、相对容差 `2e-8`，未进入调节带的 `null` 必须一致。复查时不重新执行程序。
- `detached/acceptance.json` 对照固定质量模型生成的 `wheel.pyz`、两种反馈策略和对应的交付清单。在 MCP 服务关闭后再验证反向求解、变质量拒绝和两条反馈轨迹。交付材料本身不等于使用这些材料的证据。
- `products/` 按案例还原 PCB 制造包、芯片版图、空间数据、调查库、各版 wheel 和 `.pyz`，核对同名产品内容及 `sha256.json`。`import.json` 记录各证据包导入空工程、重启再导入和逐例检查。
- 全量入口在上述检查通过后才写 `audit.json`。`revisions` 和 `unique_cases` 按全库去重，`receipts` 包含跨组重复验收。总数相同不能抵消缺组、缺件或错例。

组合专项的 25 个原题和 5 个运动控制题均通过 `advance` 处理。首题供给实际事实和要求，改题用 `base` 和 `change`，必要时给出问题和方法采信理由。请求不得提交调用列表或指定历史交付。另一次热泵有限对照按两份指定轨迹执行四轮。逐题对照 `request.json`、`advance.json`、`inspect` 取得的 `records.json` 和以回执为根的 `evidence/`。将有序 `proposals`、`plans`、`executions` 逐项与 `rounds` 的草稿、提案、计划、执行和 `plan-graph.json` 对照。提案与计划的语义检查都应为 `consistent`。按实际 `stageInput`、执行的继承记录、源调用、返回材料和检查事件核对历史。

`decisions` 的命题身份由关系、范围、契约和实参所指值的摘要决定。`argument_pointers` 可单独指定候选中的点，`materials` 仍须固定包括证书在内的整份输入。检查程序与交付逐项关联。每项 `effect` 都要与图中声明一致，委托调用同时核对 `delegatedSource` 和运行时 `entry_source`。外部执行的意图先于结果持久化，检查点序号会多于逻辑步数，须逐一核对尝试、回执和实际输出。所有组合题均核对外部动作次数为零。

所有分组案例执行完毕后，专项、底层证据审计和重复导入可并行读取各组结果，仍共用 `--jobs` 指定的并发上限。每组导入独立的空工程，重启后再次导入；各组图数和材料数都必须与导出一致。任何一项失败，即使其他测试已经通过也不签发全量结果。

## 维护者准备

在组件仓根目录操作。先由作者通过 MCP 登记、审阅和收录目标修订，确认该批 `freeze.json`。以下命令适用于同时含库、声明及冻结清单的目录，分别列出应跑清单、核验已有的单个完整工程。分组核验时将工程参数换成全部以组名命名的工程目录。完整审计使用内核环境锁定的 `pyoxigraph` 重算图摘要，读取本体锁和判据源码，不导入组件代码。已封包的库用 `$KIT/library` 替代 `.`，用 `$KIT/core` 替代 `--core` 后面的目录。

```bash
/usr/bin/python3 -I tools/verify_publication.py . --schedule
../noema/.venv/bin/python -I tools/verify_publication.py --core ../noema . /path/to/project
```

作者机需 `python3-apt`、原生工具链、`uv`、`python3-packaging`、GCC、Python 头文件及 `curl`。按 `authoring/building/offline/SHA256SUMS` 准备两版 EnergyPlus 和建筑 wheel，按原生脚本的固定摘要准备 `authoring/electronics/offline` 的 FreeRouting。Python、ASIC 和 MODFLOW 首次准备需要下载未缓存的发行物；下载缓存放在包外，Python 层可复用同一准备目录中的 wheel。

```bash
PREVIOUS="$HOME/noema-solve-qualification/verification/offline/kit-2"
KIT="$HOME/noema-solve-qualification/revision/kit"
/usr/bin/python3 -I tools/offline_native.py prepare "$KIT"
/usr/bin/python3 -I tools/offline_python.py prepare "$KIT" --core-source ../noema
/usr/bin/python3 -I tools/offline_asic.py prepare "$KIT" --cache "$HOME/.cache/noema/asic"
/usr/bin/python3 -I tools/offline_mf6.py prepare "$KIT"
../noema/.venv/bin/python -B tools/seal.py "$KIT" ../noema docs/qualification/freeze.json --baseline "$PREVIOUS"
```

若从同一平台旧包复用四层缓存，并使用独立暂存库，改用以下命令。先在全新目录完成 `--publish --only-publish`。`--staging` 从指定库取 `library.json`、`components/`；从本批 `freeze.json` 同一目录取 `review.json` 和 `receipts/`，检查作者决定、候选覆盖、图摘要、收录摘要及全部依赖文件。审查记录由发布工程保留，包根和包内库各放一份本批冻结清单。源码、声明和工具仍来自当前检出。旧包、工作树中的库和冻结清单均不改动。

```bash
ROOT="$HOME/noema-solve-qualification/revision"
KIT="$ROOT/kit"
PREVIOUS="$HOME/noema-solve-qualification/verification/offline/kit-2"
mkdir "$KIT"
cp -a --reflink=never "$PREVIOUS"/{native,python,asic,mf6} "$KIT/"
../noema/.venv/bin/python -B tools/seal.py "$KIT" ../noema "$ROOT/publication/project/freeze.json" --staging "$ROOT/publication/library" --baseline "$PREVIOUS"
/usr/bin/python3 -I "$KIT/replay.py" "$KIT" "$ROOT/reproduction" --jobs 2
```

本批使用核心 `0.6.0`、核心语义与形状 `7.0.0`。`--baseline` 指向原封存目录 `kit-2`。封包固定原包的 `inventory.json`、`freeze.json` 和 `library/library.json` 到 `verification/previous/`，随后可独立重放。对照原包的 68 项修订，仅 `motion-verify` 从 `6.0.0` 变为 `6.0.1`，声明须明确审阅旧图。逐项核对其余 67 个完整的冻结记录和库条目，包含图、收录和材料摘要。全部 136 个案例按原 ID、输入、参考、依据与容差核对，在新工程中重新运行和评估。`audit.json` 的 `previous` 记录这次比较。

原包中的 `verification/prior.json` 随包保留，对应更早的 `5.0.0` 批次。对照其 63 项、129 例时，逐一核对 `revise` 选择和明确比较过的上一版图。依次检查基础库、直线台、旋转台、柔性台审阅时可见的修订。端口 `schema` 支持内联和按完整材料 IRI 固定引用，后者核对原始字节、组件 `usesSource` 和展开后的端口结构。

`baseline.changed` 中配水 `quantifier-split` 的参考增加 `threshold = 3`。另两例变动在 `boptest-building-energy-closed-loop`，只涉及 `inputs.policy` 的实现 IRI、策略代码摘要和 `expected.policy_digest`。其余 126 例不变。两项策略的 `run.py` 都包含自身版本化的交付 IRI，升版会改变代码字节。逐项保留原 FMU、时钟故障输入、能耗、舒适度、拒收数和容差。

| 案例 | 对应策略 | 源码 SHA-256 前缀变动 |
|---|---|---|
| `same-day-ifc-baseline-feedback-clock-fault` | `heat-pump-control-policy` | `494ce494` 到 `d9fdb423` |
| `same-day-threshold-feedback-clock-fault` | `heat-pump-threshold-policy` | `97eba47d` 到 `9d52bbed` |

封包前目录只含 `native/`、`python/`、`asic/`、`mf6/`。内核源文件或本体变化后先重新准备 Python 层。封包核对各层清单、脚本、摘要与内核输入，使用临时目录按就地声明重建草稿，分别核对冻结的 `draft`、登记图的 RDF 摘要、独立收录记录及材料集合。封包不发布组件、不执行案例。

发行物来源与摘要见各层 `manifest.json`，原生层和 Python 层另有 `SHA256SUMS`。原生工具和系统包信息见重建后的 `native/usr/share/noema/native.json`，Python 许可见各 `*.dist-info`。模型、参考与许可见各自的 `spec.json`、`resources/`、`LICENSE*` 与说明。部分上游材料只有来源记录，本包用于个人本机复现。
