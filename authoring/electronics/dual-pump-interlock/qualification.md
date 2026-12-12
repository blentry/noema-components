# 离线资格记录

## 冻结判据

冻结日期为 2026-12-11。对 `cases.json` 中全部 256 个布尔输入组合，Icarus Verilog 的逐项输出必须与参考方程完全相同。总安全许可为假时两个泵命令必须为零，单泵故障只允许闭锁对应通道。`check.py` 和 `oracle.py` 均须通过。综合、器件放置布线与位流打包须成功，PCF 的十个接口引脚均须成功绑定。把一个输出位翻转后，独立 `check.py` 必须拒绝变更结果。

## 实跑结果

- 256/256 个输入组合与独立参考一致，`check.py` 通过，`oracle.py` 通过。
- 修改一个仿真输出位后，`check.py` 拒绝该结果。
- Yosys 输出 4 个 `SB_LUT4`，netlist 通过 nextpnr-ice40 HX1K-TQ144 放置布线。
- nextpnr 报告使用 6/1280 个 `ICESTORM_LC` 和 10/112 个 `SB_IO`。
- 报告的异步组合路径延迟为 4.46 ns。此设计没有时钟，数值不代表同步时序闭合或 PCB 端到端时延。
- IceStorm `icepack` 成功生成配置位流，SHA-256 为 `cef6ca000f50e1e3ce51cd8e0f018efa1df8bea36b33448f85b5a3cf11f423bf`。
- RTL SHA-256 为 `2ac0cc9b2fafa386470ea9c7eabfafc7ca28e8eb46ff3f5be722502ddb1b6fbe`。PCF SHA-256 为 `23bc4c4e72d2af60c77e6990ba9c14285cdc3fc8e42b3e5fe5025cbc451a85e9`。

## 执行环境

- 日期：2026-12-11，Asia/Shanghai。
- OS：Ubuntu 24.04 用户空间，WSL2 Linux 6.6.114.1。
- Python：3.12.3。
- Yosys：0.33-5build2。
- Icarus Verilog 和 `vvp`：12.0-2build2。
- nextpnr-ice40 和器件数据库：0.6-3build5。
- IceStorm 工具和数据：0~20230218gitd20a5e9-1。
- 器件数据库与 nextpnr 使用同一发行版本。

本地复测时，将 `iverilog`、`vvp`、`yosys`、`nextpnr-ice40` 和 `icepack` 加入 `PATH`，在本目录运行 `python3 tests/qualify.py`。整库复测使用[离线环境](../../../docs/qualification/offline.md)提供的工具和器件数据库。

## 材料、依据与许可

- `pump.v`、`pump.pcf`、`run.py`、`check.py`、`oracle.py`、`cases.json` 和测试脚本均在本目录新建，MIT 许可。
- iCEstick 引脚号按 Lattice《EB82 iCEstick Evaluation Kit User’s Guide》1.1 版，2014-08-31，Pmod 与板载 LED 表映射。Pmod 的八个 FPGA I/O 为 78、79、80、81、87、88、90、91，LED 输出使用 99 与 98。指南只依据引脚映射，不被用作逻辑正确性基准。
- Yosys 上游为 ISC 许可，nextpnr 上游为 ISC 许可，Project IceStorm 上游为 ISC 许可，Icarus Verilog 为 GPL-2+。这些是独立执行的工具，本组件不包含其源代码或二进制。
- 资格参考来自本组件明示的布尔方程，不是上游基准、器件厂商认证、标准符合性结论或现场泵组测试。

## 尚缺证据

没有验证传感器/接线故障诊断、上电和断电行为、输入阈值及滤波、接触器驱动、浪涌与隔离、电磁兼容、PCB 布局和布线、板级测试、泵水力工况或风险等级要求。引脚约束以 iCEstick 评估板为目标。工业部署所需的接口和失效行为规格尚未给出，因此该组件资格只覆盖上述 FPGA 逻辑与工具流。
