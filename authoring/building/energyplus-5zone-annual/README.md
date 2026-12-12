# EnergyPlus 五区建筑年度能耗仿真

入口为 `run(inputs, parameters)`，请求示例为 `{"request": {"run_period": "annual"}}`。目前只接受完整年度运行。参数必须包含已安装的 `energyplus_executable` 路径，且程序版本须为 EnergyPlus 26.2.0-4bd7a1f26f。

组件在 `resources/` 固定了官方 `5ZoneAirCooled.idf`、Chicago O'Hare TMY3 `.epw`、EnergyPlus 软件许可、NREL NSRDB 气象数据署名和本地生成的独立参考。运行时将逐时输出请求追加到输入模型，在系统临时目录执行官方 EnergyPlus，不在组件目录写仿真输出。

安装 EnergyPlus 26.2.0 Linux Ubuntu 24.04 x86_64 可执行包后，将其安装目录中的 `energyplus` 路径作为参数传入。固定上游安装程序为 `EnergyPlus-26.2.0-4bd7a1f26f-Linux-Ubuntu24.04-x86_64.run`，SHA-256 `e602dbe95235e853f0f51d8e99702da4a951fdb4473ebe7f463bedd4f70532e8`。下载位置和完整输入材料来源、版本、摘要记录于 `resources/SOURCES.json`。离线包通过 `ENERGYPLUS_EXECUTABLE` 选择程序，默认路径为 `/opt/energyplus26/energyplus`。

结果包含 8760 个逐时点。每点含室外温度、五个空间的平均空气温度、区域显热供暖/制冷速率和设施用电。年度设施电量使用 EnergyPlus 小时电量表求和。区域显热年度供暖/制冷量将该小时报告的 W 数值乘一小时后求和为 kWh。官方示例内存在小时级小额同时供暖与制冷报告，故检查器按输出定义分别积分，不将两者互斥作为约束。

`cases.json` 的参考值由固定版本工具对官方模型和固定气象文件实跑获得，含全年电量、区域温度极值及四个全年逐时核对点。它是本组件本地可重现实跑的参考，不是 EnergyPlus 上游发布的验收基准。测试环境为 Ubuntu 24.04.4 x86_64、CPython 3.12.3 和 EnergyPlus 26.2.0。
