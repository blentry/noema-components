# 热泵温度反馈控制策略

入口为 `run(inputs, parameters)`。调用时将唯一输入键设为 `request`。

请求体示例：

```json
{
  "samples": [
    {"time_s": 0, "predicted_zone_temperature_c": 18.0, "occupied": true},
    {"time_s": 1800, "predicted_zone_temperature_c": 20.2, "occupied": true}
  ]
}
```

默认参数为占用设定温度 20 °C、非占用回退温度 17 °C、死区 0.3 °C 和比例增益 0.5 每 °C。参数可在第二个函数参数里覆盖。第一条预测必须位于仿真相对时间 0 秒，后续时间严格递增。

返回值为 `{"result": {"controller": ..., "schedule": [...], "units": ..., "policy": ...}}`。把整个 `result` 对象传给仿真组件请求的 `strategy_result` 字段即可。该策略仅实现可解释的比例温控规则，预测室温来自调用方，不是内置建筑状态估计。

另一个输出 `policy` 投影自 `report.value.policy`，是默认策略实现的精确标识和摘要，不含自定义覆盖参数。[闭环](../boptest-building-energy-closed-loop/README.md)可据此逐步求值，或改用[二位开关](../heat-pump-threshold-policy/README.md)。`delivery/policy` 包含运行入口和本地使用说明。固定调制、饱和与死区案例不验证另一种策略。
