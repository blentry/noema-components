# EPANET Net1 供水管网水力仿真

入口为 `run(inputs, parameters)`，唯一输入键为 `request`。`request.duration_s` 可选，默认 86400 秒，须为 3600 到 86400 秒之间的整小时数。

```json
{"request": {"duration_s": 86400}}
```

结果包含 0 秒到结束时刻、每小时一个报告点。各节点输出水头、压力、高程和节点需水量，单位依次为 m、m、m、m³/s。各连接件输出始末节点、类型与有向流量，单位为 m³/s。Net1 使用英制输入，WNTR 将数值转换为 SI 单位后报告。

源网络和 EPANET 上游测试二进制参考都固定在 `resources/`。上游 EPANET 采用 MIT 许可证，WNTR 采用 BSD 3-Clause 许可证，文本随资源提供。运行需要 WNTR 1.3.2 及 `spec.json` 中的固定依赖版本。测试环境为 Ubuntu 24.04.4 x86_64 与 CPython 3.12.3。该组件验证上游示例的可复算性及水力方程，不能据此推断其他管网或实际设施满足设计要求。
