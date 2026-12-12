# ecg-link/1 离线台架试验规程

范围为 `medical-device`。判据在运行前固定。台架操作员确认接收端的数据质量报警，观察员可以尝试确认并查看结果。所有故障均在检测事件产生后注入，结论限于这条非临床回放路径。

## 固定来源和输入

- Moody G、Mark R，MIT-BIH Arrhythmia Database v1.0.0，PhysioNet 2005，DOI 10.13026/C2F305，ODC-By 1.0。原始论文见 Moody GB、Mark RG，IEEE Eng Med Biol Mag 20(3)，2001，45–50。记录 100 的头文件、波形、标注与摘要见 [上游清单](../../health/mit-bih-ecg-signal-chain/resources/manifest.json)。
- `start_sample` 取 3600、65000、544792 之一。沿用 [上游固定案例](../../health/mit-bih-ecg-signal-chain/cases.json) 的 10 秒预热、30 秒计分、360 Hz、80 ms 配对窗及 WFDB、SciPy、NumPy 独立计算的检测位置。标注按 [WFDB MIT 格式](https://physionet.org/physiotools/wag/annot-5.htm) 从 100.atr 解码。台架计分只用采样位置。配对误差以整数点累计，1 点为 1/360 秒。判据为所有参考事件一一配对，且上游 ADC 零饱和。标注仅用于事后计分。
- `overrides` 按 `frame` 递增且唯一。每帧 360 点，帧号 0 至 29，左闭右开。默认各帧 3300 mV、当前报文、无确认。可逐帧指定整数 `rail_mv`（0 至 5000）、`link`（drop、duplicate、bit_flip 或 v2）及 `ack`（operator 或 observer）。覆盖只影响该帧。

## 电子与软件接口

1. 收发器电源界限取 [TI SN65HVD75 SLLSE11H §7.3](https://www.ti.com/lit/ds/symlink/sn65hvd75.pdf) 的 3000 至 3600 mV。监测 ADC 由独立 5 V 供电，取 [TI ADS1015 SBAS473F 表 7-1](https://www.ti.com/lit/ds/symlink/ads1015.pdf) 的 ±4.096 V 档。每帧电压恒定，理想单端转换，每码 2 mV，半码向上取整，最大码 2047。保守地要求码中心 ±1 mV 都在界内。1501 至 1799 合格，1500 与 1800 为边界不确定，2047 报监测饱和，其余按低压或高压报警。模型只包含量化误差。
2. 每帧按大端发送版本字节 1、帧号字节、事件数字节、每事件 4 字节绝对样点及 2 字节 CRC。CRC 取 [Python 3.12 crc_hqx](https://docs.python.org/3.12/library/binascii.html#binascii.crc_hqx) 的 0x1021 多项式，初值 0xffff，无反射和终值异或。drop 令报文缺失，duplicate 重放上一帧的原始 v1 报文，bit_flip 在校验生成后翻转正文末字节最低位，v2 发送校验正确的版本 2。首帧禁止重放。每帧保存接收字节。物理层波形与瞬态不在模型内。
3. 以下是台架软件规则。初态 ready。任一供电或报文故障在该帧末触发 alarm，停止显示，取消既往确认。第一帧健康进入 recovering，第二帧起进入 await_ack。仅在第二帧或其后仍健康时接受 operator 当帧确认，转回 ready 并交付当前帧。observer、提前或故障帧的确认无效。再次故障重新计数。只交付 ready 帧的已验报文，停报期间无补发。

## 独立判据

`event_agreement` 和 `delivery` 分别要求事件计分合格与全部 30 帧交付。二者都通过才给 `integration=pass`，否则为 rejected。发生故障后，末帧 ready、alarm、recovering、await_ack 对应 `recovery` 的 pass、rejected、unknown、waiting。全程无故障时为 not_exercised。案例通过表示逐项重现了预期证据，包含预期拒绝和未完成的恢复。

[固定案例](cases.json) 采用独立的事件序列和预先指定的故障、抑制区间及确认结果。更换上游窗口、ADC 档位、协议字段或状态转换时，应按相应源材料重新核对测量参考、报文和状态时间线。
