# BESTEST 600 与 910 年度热负荷仿真

这个组件以同一 Tucson 天气文件一次运行 EnergyPlus 8.8 的 600 基准例和 910 高热容量南向遮阳例，各输出 8760 个逐时温度和热负荷点。请求为 request.case_numbers = ["600", "910"]，参数 energyplus_executable 指向 EnergyPlus 8.8.0 二进制。输出同时给出各自 MWh 年热量、本机复跑的逐时积分参考、上游 BESTEST-GSR v25.2 发布包记录的案例参考，以及 GSR OpenStudio 3.11 / EnergyPlus 25.2 历史汇总。

上游 v25.2 案例 ZIP 的运行记录实际报告 EnergyPlus 25.1.0-1c11a3d85f。组件保留这个实际二进制版本号和对应 600/900/910 的小型 results.json，同时另行保留 GSR 历史表中 25.2/3.11 汇总值。二者分开供交叉比较，数值不强行合并成本机 8.8 参考。

这是一套限定案例的离线仿真证据，不是 ASHRAE Standard 140 符合性结论。组件只运行两个固定案例，标准数值 acceptance tables 没有被加入工程资料，因此 checker 不给出规范 pass/fail。固定本地复跑值、上游 release 结果和历史表值分别保存，便于工程师按获授权的标准文本继续核验。
