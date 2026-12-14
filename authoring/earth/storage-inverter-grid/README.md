# 储能、逆变器与交流馈线

从调度计划出发，检查经过限幅、延迟和保护后，电网实际收到的功率能否满足设备与网络边界。四个固定案例中，正常工况和延迟限幅工况通过，传感器失效和过温工况触发闭锁并拒绝运行。

## Noema 接线

输入为 `supplied = {"request": case["request"], **case["inputs"]}`。`request` 给出电池、逆变器、故障、控制和热参数。`feeder` 仅含 `network`、`storage_bus`、`clock_s`，可独立用于停用基线。`dispatch_prices` 给出时间轴及调度购售价，和另行给出的结算价无关。每个适配器接收 `(inputs, parameters)`，返回下一组件的 `{"request": ...}`。把每个上游输出的 `result` 内容直接放入下表的键。

| 适配器 | 独立调用的组件 | 结果键 |
| --- | --- | --- |
| `prepare.battery` | `battery-dispatch` | `dispatch` |
| `prepare.inverter` | `inverter-capability-limit` | `inverter` |
| `prepare.network` | `ac-grid-storage-power-flow` | `network` |

`run.run(inputs, {})` 接收以上三个结果和原始请求，返回 `{"result": ...}`。逆变器默认有功优先。三个上游各自保留结果，`dispatch.soc_kwh` 是调度计划，顶层 `soc_kwh` 来自实际注入。每个 `operating_window` 布尔值对应一个时段，`limits` 汇总各项约束，`status` 还要求满足期末电量。

## 模型与判定

- 正 P 表示放电，正 Q 表示向母线注入无功。给潮流组件传 kW 和 kvar，由它换算成 MW 和 Mvar。馈线含一个平衡母线、一个同电压等级的 PQ 母线和一条无并联支路的串联线路，负荷和储能都在 PQ 母线。调度按各拍负荷有功之和换算净需求：正值计入负荷，负值的绝对值计入发电；不另存一份调度负荷。
- 控制采样周期等于 `interval_hours × 3600` 秒。延迟期间先输出零，随后按 `delay_steps` 取此前的限幅指令。按当前电量进一步限制有功。检测到 `sensor_loss`、`inverter_trip` 或拍初温度达到 `max_c`，当拍关闭 P 和 Q，闭锁到本次仿真结束。时段末首次达到温限时，该时段已越界，下一拍执行闭锁。
- 单节点热模型把电池充放电损耗全部计为热，忽略无功附加损耗。设时长为 h 小时，充电时储能变化率为 `-P × η充`，放电时为 `-P / η放`。热功率为 `-P - 储能变化率`。每拍环境温度和损耗恒定，稳态温度为 `T∞ = 环境温度 + R × 热功率`，拍末温度为 `T∞ + (拍初温度 - T∞) × exp(-h / (RC))`。R 用 K/kW，C 用 kWh/K。阈值和热参数取自合成工况。
- `check.check({**supplied, "result": result}, {})` 独立核对调度可行性、限幅、符号、控制、热状态、两端功率平衡和判定。线路负载率上限为额定电流的 100%，电压限值来自母线。校验通过表示证据和判定一致，运行许可看 `result.status`。现场保护整定与安全认证需要独立验证。

## 固定参考与测试

`oracle.check` 使用相同输出。参数为 `reference=case["expected"]`、`inputs=supplied`、`scope="storage-inverter-grid"` 和案例的 `atol`、`rtol`。两母线参考取接收端电压平方 u 的高压根，满足 `u² + (2(rP+xQ) - V送²)u + (r²+x²)(P²+Q²) = 0`。这里 P、Q 是扣除储能注入后的净负荷，单位 MW、Mvar，电压用 kV，阻抗用 Ω。线路电流为 `sqrt((P²+Q²)/(3u))` kA。固定参考保留解析值，小负荷下线路负载率比较允许 5×10⁻⁶ 相对误差。

在本目录用安装了 `requirements-test.txt` 的 Python 3.12 运行。测试直接调用三个真实上游，分别翻转有功和无功后重新求解潮流，并对时钟、控制、温度、电量和结论做变异测试。

```sh
python -m unittest discover -s tests -v
python tests/run_integration.py
```

第二条命令重放 `tests/fixture.json` 的原始两时段案例。运行记录默认写入 `tests/storage-inverter-grid-integration.json`，可用 `EARTH_EVIDENCE_DIR` 指定目录。
