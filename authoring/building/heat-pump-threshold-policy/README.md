# 热泵二位开关控制

输入与[比例策略](../heat-pump-control-policy/README.md)相同。逐个读取从 0 秒起递增的温度、占用样本。占用目标 20 °C，空置目标 17 °C；低于目标时热泵、风机和循环泵全开，等于或高于目标时全关。无滞回和最短启停时间，不是实物控制建议。

`run(inputs, {})` 输出 `result.schedule` 以及 `result.policy`。后者投影成 `HeatPumpFeedbackPolicy` 端口，标明实现和源码摘要，交给[反馈回路](../boptest-building-energy-closed-loop/README.md)使用。`delivery/policy` 提供对应的独立入口和许可。组件按[开关真值表](cases.json)核验；全天回路的仿真结果使用单独的固定案例，不由这张表推断。
