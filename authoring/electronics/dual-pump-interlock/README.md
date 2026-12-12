# 双泵低压命令故障联锁逻辑

这个组件把两台泵的自动/手动请求选择、总安全许可和单泵故障信号实现为组合逻辑。输入字段见 `cases.json`。`auto_request`、`manual_request` 和 `pump_fault` 都是 2 位整数，bit 0 对应泵 1，bit 1 对应泵 2。两个请求位可以同时为真。

运行入口是 `run.run(inputs, parameters)`。调用形态为 `inputs={"request":{"vectors":[...]}}`，输出为 `{"result":{...}}`。运行会用 Icarus Verilog 仿真请求中的全部向量，用 Yosys 综合，并在 iCE40HX1K-TQ144 上执行放置布线和 IceStorm 位流打包。`parameters.tools` 可覆盖 `yosys`、`iverilog`、`vvp`、`nextpnr-ice40` 和 `icepack` 的可执行文件路径。

`check.check(outputs, parameters)` 和 `oracle.check(outputs, parameters)` 分别独立重算命令方程，不调用 `run.py`。离线资格数据包含全部 256 种输入组合。可用 `python3 tests/qualify.py` 重跑。工具须在 PATH 中，或者用 `NOEMA_YOSYS`、`NOEMA_IVERILOG`、`NOEMA_VVP`、`NOEMA_NEXTPNR_ICE40`、`NOEMA_ICEPACK` 指向对应可执行文件。

## 方程与边界

设所选请求 `r = auto_mode ? auto_request : manual_request`。输出逐位计算为 `pump_command = r AND {2{safety_ok}} AND NOT pump_fault`。安全输入为假时两个命令都为假，泵自身故障只闭锁相应泵。此实现允许两台泵同时运行。

这是 3.3 V 逻辑级演示设计。它不含任何传感器、诊断覆盖、状态机、驱动器、电气隔离或电机负载，也没有定义断线/上电期间的硬件电平。位流不能直接驱动泵接触器。iCEstick 的 Pmod 输入和板载 LED 输出只用于 FPGA 板级逻辑演示。

## 来源与许可

RTL、PCF、检查器和用例由本组件作者编写，许可为 MIT，见 `LICENSE`。iCEstick 引脚号据 Lattice iCEstick User Guide 的连接器/LED 表选取，工具按各上游项目许可运行。没有复制 KiCad 示例或其他外部设计文件，也没有外部运行时资产。工具包精确版本和本次执行记录见 `qualification.md`。
