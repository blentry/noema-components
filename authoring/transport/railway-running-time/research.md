# 铁路运行时分组件的来源核对

查阅日期为 2026-12-11。下列官方 FRA 材料说明铁路列车性能仿真的物理背景。组件只采用明确输入的牵引力、功率、制动力、坡度与速度相关阻力，不导入上游软件，也不声称复制它的具体数值方法。

- FRA 国家交通图书馆所载 *The USDOT/TSC Train Performance Simulator* 说明其列车仿真使用牛顿运动定律、阻力、机车牵引与制动，并列出经验阻力表达式。此为本组件所选纵向模型边界的官方工程参照。其软件输出与本组件的实现和用例期望并未进行等价性声明。来源：[FRA/ROSA P 记录及报告](https://rosap.ntl.bts.gov/view/dot/10808)。
- W. J. Davis 的 1926 年论文 *The Tractive Resistance of Electric Locomotives and Cars* 是该官方模拟器报告引用的列车阻力经验公式来源。FRA/ROSA P 将收录材料标记为公有领域。此组件不复用该论文的车辆系数，调用者提供 SI 系数。来源：[FRA/ROSA P 记录及扫描件](https://rosap.ntl.bts.gov/view/dot/79072)。
- 案例中的期望时分和能量并非取自上述报告。它们按用例逐条列明的匀加速、恒定阻力、匀制动公式独立推导。这个参照适合查计算和单位错误，不代表现实列车性能验证。

报告只作为建模背景。运行依赖的受力和轮周功关系由[纵向模型](../longitudinal-balance/README.md)交付，实现由同一修订的 `exports.balance` 供给。源代码使用 Python 标准库，组件代码按 MIT License 提供。
