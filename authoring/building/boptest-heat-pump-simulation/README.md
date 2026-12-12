# BOPTEST 水系统热泵建筑仿真

入口为 `run(inputs, parameters)`，请求示例：

```json
{
  "start_time_s": 0,
  "duration_s": 60,
  "step_s": 30,
  "strategy_result": {
    "controller": "proportional-zone-temperature",
    "schedule": [
      {
        "time_s": 0,
        "controls": {
          "oveFan_activate": true,
          "oveFan_u": 1,
          "oveHeaPumY_activate": true,
          "oveHeaPumY_u": 0.85,
          "ovePum_activate": true,
          "ovePum_u": 1,
          "oveTSet_activate": true,
          "oveTSet_u": 293.15
        }
      }
    ]
  }
}
```

`strategy_result` 应直接接收策略组件的 `result` 对象。时间点相对本次仿真起点，控制值由 FMPy 在相邻输入点间线性插值。绝对仿真起点对应 FMU 内置天气时间轴。输出序列包含室温、压缩机功率、冷凝器和蒸发器热流、COP、风机及循环泵功率、压缩机控制量和室外干球温度。累计能量使用输出点间梯形积分，单位为 kWh。

FMU 来源为 BOPTEST v0.8.0 的固定提交，许可证为仓库随附的修订 BSD 3-Clause 许可证。FMU 的二进制分发要求与许可证文本一并保留。临时运行库来自 conda-forge 的 libgfortran-ng 7.5.0，GPL-3.0-with-GCC-exception。资源归档、原始参考文件、许可证与 SHA-256 都记录在 `resources/SOURCES.json`、`resources/SHA256SUMS` 和 `resources/BOPTEST-LICENSE.md`。运行时仅在系统没有兼容的 libgfortran.so.4 时把固定归档中的共享库解到临时目录，执行后清理。此 FMU 面向 Linux x86_64。FMPy 0.3.22 对官方模型描述中的若干旧式 causality/variability 组合会拒绝严格校验，因此运行时关闭该元数据校验，随后由独立基准参考和热力学不变量检查结果。

本组件使用原生 FMU，没有运行 Docker 服务。组件测试在 CPython 3.12.3、FMPy 0.3.22、NumPy 1.26.4 和 Ubuntu 24.04.4 x86_64 上执行。
