# 离线数据与固定方式

`100.dat` 和 `100.hea` 是 PhysioNet MIT-BIH Arrhythmia Database 1.0.0 的原始记录 100 文件，已随组件提供。来源、文件字节数和 SHA-256 摘要见 `manifest.json`。许可为 Open Data Commons Attribution License v1.0，来源须按清单归属，并引用 Moody 与 Mark 的数据库记录及论文。

集成时把两个文件一并放在 `resources/`，按各自的 SHA-256 摘要固定原始字节。运行代码会重新计算并核对摘要，缺失或改变时会报错。离线运行不访问 PhysioNet，也不需要额外数据资产。

信号文件使用 WFDB format 212。每个采样帧由三个字节装入两个 12 位有符号 ADC 计数。头文件给出的 ADC zero 为 1024，增益为 200 ADC 计数/mV，因此输出 mV = (ADC count - 1024) / 200。头文件给出的采样率为 360 Hz。

这只是数字信号解码和单位换算交付物。文件来源公开且真实，但回放结果不等于经过诊断的临床标注，也不支持临床用途。
