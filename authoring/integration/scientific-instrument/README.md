# Bor 仪器回放

仪器用三样东西：采样协议 `request`、线性校准模型 `model`、三条逐小时共址原始读数 `observations`。不需要把整份校准报告送进仪器，也不需要重新拟合已有模型。

## 从校准请求开始

给 `ParticulateInstrumentSamplingReplayRequest` 和 `SensorCalibrationIndependentTemporalHoldoutRequest` 两份实值，要求 `ParticulateInstrumentAcquisitionAndUncertaintyReport`。所有概念前缀均为 `urn:noema:concept:`。校准请求必须选对通道和连续三小时，不能直接用 522 小时完整 B2 代替。例：训练用完整 B1，PM25_M1 配 PM25_SEPA，留出从 2025-09-09 18:00:00 至 20:00:00，含两端。时间标签沿用原数据。

PAQMON 校准组件仍独立交付训练与留出报告，也能从该报告分别交付 `ParticulateLinearCalibrationWithHAC` 和 `ParticulateHourlyCollocationObservations`。后者带传感器列、参考列、单位、CSV 摘要和原始读数，不含预测。仪器没有预先指定校准组件。`prepare.py` 只为本地回归测试构造协议对应的校准请求，不进入运行流程。

## 换一个留出时窗

首题只要求仪器报告。第二次用 `advance` 的 `base` 指向首题回执，以 `change` 提交新协议与新观测。核心从既有执行中取出已核查的模型，只需再次回放。`m1-range` 使用 2025-09-11 16:00:00 起的三条记录，第三条原始值超出训练量程，保留读数但停报浓度，总判定为 `unknown`。运行检查通过表示正确识别了越界，并不表示设备合格。

模型和观测无需出自同一次运行。独立检查仍核对原始 CSV 来源、站点、粒径与通道、单位、时间窗、训练量程、系数、完整 HAC 协方差、残差和实际源行。`cases.json` 中的四份固定输入来自各自的独立高精度参考模型和原始读数，原期望结果不变。另用[真实 MCP 验收](../../earth/README.md)核验校准组合和直接复用。数据归属与方法边界见 `spec.json`。
