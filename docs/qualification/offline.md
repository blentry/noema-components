# 离线重建与资格核验

## 从封好的包重放

在 Ubuntu 24.04 x86_64 上解包到常规 Linux 文件系统。宿主需要系统 Python 3.12、GNU tar、gzip、`unshare`、`bwrap` 和非特权用户命名空间。在含 `inventory.json` 的包根目录运行，输出目录须全新，内存有限时调低 `--jobs`。

```bash
unshare -Urn /bin/true
bwrap --unshare-all --ro-bind / / /bin/true
/usr/bin/python3 -I replay.py . ../reproduction --jobs 4
```

也可按顺序分别追加 `--step build`、`--step cases`、`--step audit`，三次共用同一包和输出目录。失败时保留目录和各组日志，从头复测另选目录。仅完成构建或案例执行不代表通过验收。

每次入口重算 `inventory.json` 中所有文件的 SHA-256 并核对文件集合。原生层用 `unshare -Urn` 安装，其余执行在 `bwrap --unshare-all` 内进行，只开放本机回环。包只读挂到 `/kit`，输出挂到 `/runtime`。用 `core/` 及锁定工具重建内核 wheel，核对构建输入与各 Python 环境的安装记录。OpenROAD、KLayout、SKY130hd 和 MODFLOW 使用独立的固定材料。

## 如何判断完整

`library/library.json`（格式 2）、`freeze.json` 和 `library/authoring/*/*/spec.json` 必须一一对应。每项修订为 `component:version`。`publish` 登记的图不含收录决定；`admit` 将实际候选、审阅摘要、作者五项决定和收录摘要置于库索引的 `admission`。审计重算两项摘要，核对决定及 `compared` 是否覆盖实际候选。导出的知识图按图用途、图摘要和声明逐项核对，不能拿工程内有图当成已收录的证据。

以声明的 `key`、`group` 和 `dependencies` 计算每组应跑的组件及全部上游，核对每个 `usesGraph` 指向的修订。只提供材料的上游也要在本组验收；同组多次使用同一修订只跑一套固定案例，跨组使用则各组都要出具证据。

- `results/组名/` 下的 `freeze.json`、`receipts/`、`materials/`、`artifacts/`、`export.json` 和 `evidence/` 分别记录条件、逐例回执、固定输入与参考、交付、导出汇总和证据包。`case_source` 固定就地 `cases.json` 的原始文件摘要。每例还要核对请求、独立参考、来源、容差、检查步骤和判断。准确再现预期的拒绝或未知也可以是通过的固定案例，边界见 `library/docs/qualification/basis.md`。
- `inputs`、`outputs` 是具名端口数组。主请求固定在 `案例-input.json`，其余材料在 `案例-input/端口名.json`。逐项核对冻结的 `input`、`inputs` 和回执 `request_sha256`、`inputs_sha256`。`projectFrom` 和 `pointer` 指定从主输出取值的位置。审计分别核对普通运行与资格计划的投影、实际值、传给检查器的全部端口、执行和判据摘要。`claim_results` 将每项主张关联到具体调用、检查事件、制件及来源，包含组件检查和资格复查，不能把两次检查当成两个独立案例。
- `regressions/` 保存组件测试日志。`handoff/handoff.json` 记录按声明的固定答复执行等待、错误请求、重启、答复、相同答复重放和冲突答复。真实会话证据单独留在研究包。
- `studies/natural.json` 记录五次按目标组合的调用与历史复用。储能先按同一工况计费，再分别改结算价和优化价；仪器先用校准模型和观测，再沿用模型换时窗。每项的目标草稿、提案、计划和运行结果见 `studies/natural/`。
- `detached/acceptance.json` 对照固定质量模型生成的 `wheel.pyz`、两种反馈策略和对应的交付清单。在 MCP 服务关闭后再验证反向求解、变质量拒绝和两条反馈轨迹。交付材料本身不等于使用这些材料的证据。
- `products/` 按案例还原 PCB 制造包、芯片版图、空间数据、调查库、各版 wheel 和 `.pyz`，核对同名产品内容及 `sha256.json`。`import.json` 记录各证据包导入空工程、重启再导入和逐例检查。
- 全量入口在上述检查通过后才写 `audit.json`。`revisions` 和 `unique_cases` 按全库去重，`receipts` 包含跨组重复验收。总数相同不能抵消缺组、缺件或错例。

## 维护者准备

在组件仓根目录操作。先由作者通过 MCP 登记、审阅和收录目标修订，确认该批 `freeze.json`。以下命令适用于同时含库、声明及冻结清单的目录，分别列出应跑清单、核验已有的单个完整工程。分组核验时将工程参数换成全部以组名命名的工程目录。完整审计使用内核环境锁定的 `pyoxigraph` 重算图摘要，读取本体锁和判据源码，不导入组件代码。已封包的库用 `$KIT/library` 替代 `.`，用 `$KIT/core` 替代 `--core` 后面的目录。

```bash
/usr/bin/python3 -I tools/verify_publication.py . --schedule
../noema/.venv/bin/python -I tools/verify_publication.py --core ../noema . /path/to/project
```

作者机需 `python3-apt`、原生工具链、`uv`、`python3-packaging`、GCC、Python 头文件及 `curl`。按 `authoring/building/offline/SHA256SUMS` 准备两版 EnergyPlus 和建筑 wheel，按原生脚本的固定摘要准备 `authoring/electronics/offline` 的 FreeRouting。Python、ASIC 和 MODFLOW 首次准备需要下载未缓存的发行物；下载缓存放在包外，Python 层可复用同一准备目录中的 wheel。

```bash
KIT="$HOME/noema-composition-qualification/kit"
/usr/bin/python3 -I tools/offline_native.py prepare "$KIT"
/usr/bin/python3 -I tools/offline_python.py prepare "$KIT" --core-source ../noema
/usr/bin/python3 -I tools/offline_asic.py prepare "$KIT" --cache "$HOME/.cache/noema/asic"
/usr/bin/python3 -I tools/offline_mf6.py prepare "$KIT"
../noema/.venv/bin/python -B tools/seal.py "$KIT" ../noema docs/qualification/freeze.json
```

若从同一平台旧包复用四层缓存，并使用独立暂存库，改用以下命令。先等该批收录完成。`--staging` 只从指定目录取 `library.json`、`components/`，将该批冻结清单同时放进新包根和包内库，源码、声明和工具仍来自当前检出。旧包、工作树中的库和冻结清单均不改动。

```bash
ROOT="$HOME/noema-composition-qualification"
KIT="$ROOT/kit"
mkdir -p "$KIT"
cp -a --reflink=auto "$HOME/noema-offline"/{native,python,asic,mf6} "$KIT/"
UV_OFFLINE=1 unshare -Urn /usr/bin/python3 -I tools/offline_python.py prepare "$KIT" --core-source ../noema
../noema/.venv/bin/python -B tools/seal.py "$KIT" ../noema "$ROOT/publication/project/freeze.json" --staging "$ROOT/publication/library"
/usr/bin/python3 -I "$KIT/replay.py" "$KIT" "$ROOT/reproduction" --jobs 4
```

封包前目录只含 `native/`、`python/`、`asic/`、`mf6/`。内核源文件或本体变化后先重新准备 Python 层。封包核对各层清单、脚本、摘要与内核输入，使用临时目录按就地声明重建草稿，分别核对冻结的 `draft`、登记图的 RDF 摘要、独立收录记录及材料集合。封包不发布组件、不执行案例。

发行物来源与摘要见各层 `manifest.json`，原生层和 Python 层另有 `SHA256SUMS`。原生工具和系统包信息见重建后的 `native/usr/share/noema/native.json`，Python 许可见各 `*.dist-info`。模型、参考与许可见各自的 `spec.json`、`resources/`、`LICENSE*` 与说明。部分上游材料只有来源记录，本包用于个人本机复现。
