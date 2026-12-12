# 从离线包重建首批工程

在 Ubuntu 24.04 x86_64 同类机器上解开归档。宿主需要系统 Python 3.12、GNU tar、gzip、`unshare` 和 `bwrap`，内核允许非特权用户命名空间。运行前确认能创建命名空间。使用常规 Linux 文件系统与全新输出目录。并行数可按内存调低。

```bash
cd noema-offline
python3 -I replay.py . ../reproduction --jobs 4
```

入口先逐文件核对 `inventory.json`。原生层在 `unshare -Urn` 下安装，其余步骤在 `bwrap --unshare-all` 中运行，只开放本机回环，包映射到只读 `/kit`，输出映射到 `/runtime`。`core/` 保存内核构建输入。用包内构建工具从源码生成 wheel，再逐个核对输入摘要。六套环境为 core、building、mechanics、grid、gis 和 opf。OpenROAD、KLayout、SKY130hd 与 MODFLOW 单独安装。求解器使用固定二进制和模型材料。

`--step build`、`--step cases`、`--step audit` 可依次运行。运行中止后保留相关目录与日志。要从头复测，另选新目录。六组各有独立的 MCP 服务和工程，使用同一个只读库。重复使用的进程运行器按唯一案例计一次。

- `results/组名/receipts/` 给出目标、提议、计划、执行与独立判断。`artifacts/` 存交付，`evidence/` 存可移交的图与材料，`freeze.json` 记录该组的冻结条件。
- `regressions/` 记录各组件独立测试。`audit.json` 为汇总核对结果。`products/` 按摘要还原 PCB 制造包、芯片版图、空间数据、调查库和两个版本的软件包。
- `handoff/handoff.json` 记录缺功耗条件时的等待、错误请求、重启、答复、相同答复重放与冲突答复。固定输入在 `library/authoring/core/engineering-study/handoff.json`。离线回放使用固定答复。实际 Codex 会话的独立证据在 `codex/`。
- 审计核对各组与冻结库。`import.json` 记录每个证据包导入独立空工程、重启再导入及逐例查验。六组共 108 次执行和对应资格评估，其中 5 次是对同一个基础案例的重复验证。MCP 交接和真实会话另外记录。
- `library/docs/qualification/basis.md` 按路线说明公开来源、项目容差和模型限制。`freeze.json` 和各组件 `cases.json` 共同记录参考与摘要。固定案例准确再现拒绝或未知也算资格通过。

## 材料来源与再封装

各层 `manifest.json`、`SHA256SUMS` 记录发行物版本和摘要。原生层重建后的 `native/usr/share/noema/native.json` 列出系统包和附加工具，许可证保留在相应发行物目录。Python 包的许可见安装后的 `*.dist-info`。模型、数据和参考来源见各自 `spec.json`、`resources/`、`LICENSE*` 与说明文件。部分上游材料只有来源记录，未给出逐文件许可。本包按个人本机复现准备。

维护者可使用组件仓 `tools/offline_{native,python,asic,mf6}.py` 的 `prepare` 子命令准备四层。原生层使用作者机已安装的 Ubuntu 软件与 `authoring/building/offline/native` 中两版 EnergyPlus、`authoring/electronics/offline` 中 FreeRouting 2.6.0，Python 层使用建筑组已下载的 wheel 和锁定清单。下载缓存独立于 Git。已备好的离线包包含重建所需材料。将四层与 Codex 工程证据放入新包目录后，在组件仓运行 `python3 -B tools/seal.py 包目录 ../noema docs/qualification/freeze.json`。修改组件时须先通过 MCP 重新发布、冻结和验收相应修订。
