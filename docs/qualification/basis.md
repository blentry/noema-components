# 68 个组件、136 个固定案例的资格依据

这些案例限定了输入、工具版本、预期结果与容差。按[覆盖矩阵](../research/process-component-review/coverage.md)归类，12 条路线都有可核对的实例。下文把 63 个组件的 117 例归入主路线，5 个跨领域组合的 19 例单列。上游被重复调用时只计一次。每条路线还缺哪些证据，见各节末尾。

本说明对应 `motion-verify` 的 `6.0.1` 和其余 67 项的 `6.0.0`。与此前 68 项清单相比，全部 136 例保留原始输入、参考和容差。`5.0.0` 的 63 个组件、129 例仍按原声明键、组件 IRI 和案例 ID 追踪。封包时以 [freeze.json](freeze.json) 中逐项列出的完整图 IRI 为准，文件摘要见包根 `inventory.json` 的 `freeze.json` 项。按声明分组验收时，同一上游在不同组分别出具回执。执行结果见各项目的 `receipts/`、`artifacts/` 和 `evidence/`。清单本身不表示案例已通过。

| 与 `5.0.0` 对照 | 案例变化 |
|---|---|
| 原有 126 例 | 冻结 `cases[]` 逐项相同。实现、图摘要与资格记录仍按新修订核验。 |
| `water-price-proof` 1 例 | `quantifier-split` 的预期结果增加 `threshold = 3`，由换水证书和两方案成本相等推出。实际点价未知时仍需补证。 |
| `boptest-building-energy-closed-loop` 2 例 | 两项反馈策略的修订引用随版本更新，核对新版 `inputs` 和 `reference`，不移用旧版证据。 |
| 新增 5 项、7 例 | 运动控制的设计与核查各 2 例，三台装置的物理模型各 1 例。 |

分组回执共 141 份，其中 `earth` 48、`health` 29、`software` 26、`building` 12、`fields` 18、`devices` 8。组间重复项是进程执行器。按目标组合、改题、冷算对照与核查方法迁移另见[离线复验](offline.md)，不计入固定案例数。

## 怎样查证

1. 表内组件名是冻结键，链接指向同名源目录。`spec.json` 的 `sources` 列出原始资料，`scope` 给出范围，`verification` 说明验证方法。`dependencies` 固定图修订，`calls` 和 `imports` 分别声明调用与所需材料组。对照[公开依据索引](../research/process-component-review/sources.md)和[批次操作](../../tools/campaign/README.md)查阅作者选择及发布过程。
2. 在同目录 `cases.json` 按表内 `id` 查 `request`、`parameters`、`inputs`、`basis`、`expected`。按 [qualify.py](../../tools/campaign/qualify.py) 核对 `case_source` 原文件摘要。`input` 为合并参数和固定文件引用后的主请求摘要，`inputs` 按额外输入名逐项固定，`reference` 为预期结果摘要。三者均按键排序、紧凑 UTF-8 JSON 计算。正式案例 IRI 为冻结的 `revision` 加 `/case/` 和编码后的 `id`。`car-cycle-energy`、`requirements-trace`、`python-process-runner` 的修订名分别使用 `longitudinal-drive-cycle-energy`、`requirements-to-verification-matrix`、`offline-python-process-runner`。
3. 先看 `run.py` 和 `check.py` 的结构、物理关系或交付检查，再看 `oracle.py` 对哪些字段与固定参考做比较。需求矩阵用 `oracle.py` 做运行检查、`qualification_oracle.py` 做资格比较。矩阵和进程直接绑定，其余组件经[参考适配器](../../tools/bindings/reference.py)核对请求及案例范围，要求原参考通过、整体扰动的参考被拒绝。整体扰动只能证明比较器对部分差异敏感。各字段覆盖仍取决于比较器代码。
4. **资格通过与工况结论分开读。** 例如测量丢帧的正确输出可能是 `rejected`。完整复现该拒绝才符合案例。`unknown`、`review`、`waiting` 也要看它们属于结果内哪个字段。

## 数值怎么判

表中 `a/r` 依次为绝对、相对容差，前者沿用被比字段的单位，后者无量纲。除另注外，按 Python `math.isclose` 比较，差的绝对值须小于等于 `max(a, r × max(abs(实值), abs(参考)))`。交通路线下表的四个应用用加法界 `a + r × abs(独立计算基准)`，各量取值见对应比较器。精确指列出的离散值、字段、摘要或结构按代码相等，不推定整个输出逐字节相同。

**下列容差均为项目判据。** 公开材料有的给出数值、测量、器件范围或公式，有的只给输入和工具。没有把项目选取的误差带算作出版方、行业或监管方规定的验收带。67 例显式给出两项，3 例仅给 `atol`，59 例均省略。表中“默认”指比较器补入，“内定”指代码固定。运行检查另有残差、时序或物理边界，不能拿参考比较容差替代。尤其要区分以下三种证据。

- 公开参考可直接核对选定量，例如 T3 的点温、PGLib 的取整目标、EPANET 仓库的二进制结果。公开数值的末位精度限制了能作出的判断。
- 解析推导、手算或另一套实现可以检查算法。共同的假设、源数据或底层库仍可能引入共同误差。
- 同一引擎的独立复跑可以检查复现性。对现场精度、规范符合性或不同工况的性能，仍需独立观测、适用的验收表和额外案例。

## 01 通用工程系统

| 组件与案例 | 输入、交付与判据 | 来源与界限 |
|---|---|---|
| [requirements-trace](../../authoring/core/requirements-trace/) · 2<br>`complete-two-requirements`<br>`incomplete-requirement-is-preserved-as-gap` | 需求逐条生成验证矩阵。行标识唯一，原文保留，验收条件、方法和证据种类缺项要列明。整表及完整、待澄清计数精确匹配。 | NASA 系统工程手册、OMG SysML 2.0 给出追踪背景。两张参考表由项目编写。 |
| [engineering-study](../../authoring/core/engineering-study/) · 4<br>`dominance`<br>`trade-off`<br>`temperature-role`<br>`unfinished-brief` | 恒温箱需求调用上项形成矩阵，检查分配、接口方向、单位、角色、时钟和对象。按闭区间筛选后比较各指标，逐维不差且至少一维更优才支配。依次应得 A、A/B 待选、温度角色冲突拒绝、缺 P 待审。精确核对状态、前沿、冲突、发现、影响对象和复查项。 | NASA 手册 6.2、6.3、6.8。项目手算功耗与时延，传感器变更波及控制器和记录器。 |

有限候选集之外的方案质量、完整系统架构及作者最终取舍仍待外部判断。`clarify` 可触发外部答复，`handoff.json` 属于单独交接，四例里的缺项报告不能计作一次交接恢复。

### 有界线性优化与证明

| 组件与案例 | 输入、交付与判据 | 来源与界限 |
|---|---|---|
| [finite-linear-solve](../../authoring/earth/finite-linear-solve/) · 2<br>`signed-shadow`<br>`integer-and-relaxation` | 连续例 `z = 10/3`，成本 `4/3`，行乘子 `-2/3`；整数例 `k = 4`，成本 `4`，连续松弛行乘子 `1/4`。按解析参考精确匹配。 | SciPy HiGHS 浮点解经分母不超过一百万的有理数重建。系数须按模型行单位和变量单位给定。没有交付候选不表示不可行。 |
| [finite-linear-proof](../../authoring/earth/finite-linear-proof/) · 3<br>`integer-ceiling-closes-gap`<br>`feasible-without-bound`<br>`strict-counterexample` | 分别核查可行性、成本、松弛下界、目标整性与最优性。下界 `13/4` 在目标保证取整数时给出 `4`；只有成本 `4` 的可行点时最优性为 `unknown`；可行反例成本 `2` 时，原点最优性为 `fail`。 | 由线性约束的加权和与变量界推出下界。用有理数独立核对，不调用求解器，按手算结果精确匹配。更便宜的见证本身不一定最优。 |

两项共享建模语法。模型必须有有限上下界、线性约束和同一成本单位的仿射最小化目标。整数变量不自动保证成本取整数；连续松弛下界也不自动成为可交付解。`assertions` 列出可回答的问题和对应的报告字段，具体结论还需绑定本次模型、候选和获采用的核查修订。

[factory-batch-model](../../authoring/earth/factory-batch-model/) · 2 例 `three-hours`、`four-hours`。合成订单须交付两整批，自制一批用两工时、成本 1；外包一批不占用本厂工时、成本 2。逐列核对整数域、边界、工时、订单等式和费用。三小时最多自制一整批；四小时可自制两批。两例核验建模，另外的工厂组合才实际调用求解与证明。三小时的松弛下界 `5/2` 经整数成本证明得到 3，四小时下界 2 可直接达到。未覆盖外包延期、多期排产或实际生产。

## 02 机电与信息物理系统

| 组件与案例 | 模型与判据 | 参考与容差 |
|---|---|---|
| [ctms-dc-motor-speed-loop](../../authoring/mechanics/ctms-dc-motor-speed-loop/) · 2<br>`ctms-canonical-unit-step`<br>`ctms-double-setpoint-linearity` | 电机与 PID 状态积分，对照独立闭环传递函数的单位及双倍阶跃。比较峰值、峰时、上升、超调、2% 调节时间、终速及误差。 | 密歇根大学 CTMS Motor Speed 建模及 PID 教程，项目采样计算，`2e-6/2e-6`。 |
| [sampled-motor-delay-fault](../../authoring/mechanics/sampled-motor-delay-fault/) · 3<br>`sampled-no-delay-nominal`<br>`one-sample-command-delay`<br>`actuator-stuck-zero-after-sample-three` | 10 ms 采样的一阶模型，按指数递推核对速度数组、指令队列与故障拍。比较无延迟、一拍延迟和第 3 号采样起卡零。 | CTMS 为建模背景，项目一阶递推参考，`1e-12/1e-10`。 |

两套模型各自验证，缺实机参数辨识、负载变化试验和实时调度证据。工业设备组合另有电机与液位反馈。

## 03 电子产品与 PCB

[dual-pump-pmod-stimulus](../../authoring/electronics/dual-pump-pmod-stimulus/) · 1 例 `dual-pump-pmod-fabrication-board`。按 iCEstick 手册表 3、PCF 和项目 `requirements-v2.json` 核对 J2 的 12 针映射。KiCad 与 FreeRouting 2.6.0 生成板和制造包。精确核对 60 × 38 mm 板框、3 个通孔器件、37 个通孔焊盘、1 个通孔过孔、违规和未连接项均为零。解包检查网络、Gerber、钻孔、报告、需求及变更记录与摘要。缺实板装配、电气测量、信号完整性及环境试验。

## 04 数字芯片与物理实现

[dual-pump-asic](../../authoring/electronics/dual-pump-asic/) · 1 例 `sky130hd-20ns-trip-rearm-and-physical-closure`。依据 OpenROAD、ORFS 的 SKY130hd 平台与标准单元资料，项目规定 20 ns 时钟。RTL 与布线后逻辑仿真各 27 个时刻须精确匹配手算的时间、使能和双泵命令，检查清零与重使能。核对 64 × 64 µm、引脚、GDS 字节及摘要。布线、天线、所选 KLayout 规则违规均为零，LVS 匹配，建立与保持裕量有限且非负。覆盖固定平台与规则集，多工艺角、晶圆厂完整签核及硅后验证在范围外。

## 05 工业控制设备

[dual-pump-interlock](../../authoring/electronics/dual-pump-interlock/) · 1 例 `all-256-combinational-input-states`。iCEstick 手册、Yosys、nextpnr、IceStorm 提供平台与工具依据。Icarus 穷举 8 位输入的 256 种组合，逐项精确核对手动或自动请求经许可和逐泵故障屏蔽后的命令。另查 iCE40 综合、布局布线、位流和摘要。状态锁存及复位在工业组合中检查。缺 PLC 扫描周期实测、板上联调和现场安全等级证据。ASIC 是另一个带时钟的设计。

### 三台装置的运动控制

这些案例核对给定线性模型、采样、扰动与限幅下的离散设计和闭环计算。设计只使用给定的名义模型。部署的控制器读取参考和驱动端测量，按状态递推。评分按负载侧位置计算。以下固定案例与闭环组合、真实 AI 研究分别计数，均不证明实际设备的性能。

| 组件与案例 | 参考依据 |
|---|---|
| [motion-linear](../../authoring/motion/motion-linear/) · `linear-position` | 牛顿平衡下三种质量对 1 N 的加速度分别为 1/2、4/9、4/7 m/s²。 |
| [motion-rotary](../../authoring/motion/motion-rotary/) · `rotary-position` | 转动惯量下三种负载对 1 N·m 的初始角加速度分别为 20、1000/57、1000/43 rad/s²。 |
| [motion-transmission](../../authoring/motion/motion-transmission/) · `two-inertia-position` | 单位扭转下轴传递 8 N·m，两端力矩方向相反。负载扰动除以各自转动惯量得到角加速度。 |
| [motion-design](../../authoring/motion/motion-design/) · `scalar-integrator`、`damped-position` | 标量 Riccati 方程的正根给出反馈和估计增益 `(sqrt(5)-1)/2`。阻尼模型对照 `exp(-0.01)` 及恒力积分。 |
| [motion-verify](../../authoring/motion/motion-verify/) · `one-tick-step`、`negative-pulse-recovery` | 以单步恰到阈值及负阶跃末窗内 0.1 m 偏移核对边界。后例在 0.3 s 恢复，未达要求。 |

`motion-verify` 的两例固定资格仍使用矩阵控制律。新增的[程序入口](../../authoring/motion/motion-verify/USAGE.md)通过组合专项验证。对 A、B、C 三份控制程序及 C 上的两份刚性反例，在相同模型、采样和扰动下逐拍核对驱动命令与负载位置。每组 3 个工况，合计 15 个工况。程序重放与原 5 组组合题共用样本，单独记录结果，固定案例数不变。原版配对实验中 C 仅 1 对减少重复开发，未达到至少 2 对的要求。后续程序验证不改变这次实验结论。

## 06 结构、流体、热和多物理场

| 分支、组件与案例 | 参考来源和检查量 | 项目判据 |
|---|---|---|
| 结构 [elastic-bar-fe-study](../../authoring/mechanics/elastic-bar-fe-study/) · 1<br>`uniformly-loaded-steel-bar` | Solid Mechanics 第 4.1 节及一维均布载荷平衡。重组刚度与载荷，核对固定端和残差。 | 端伸长 1 µm、反力大小 2000 N，`1e-12/1e-8`。 |
| 流体 [poiseuille-channel-fe](../../authoring/mechanics/poiseuille-channel-fe/) · 1<br>`laminar-plane-channel-32-element-reference` | NASA 平行板流动公式。复核无滑移、弱式和积分。中心速度 1.25 m/s，连续单位跨度流量约 0.0083333333333 m²/s。 | 32 个线性单元的流量为连续解乘 `1−1/32²`，实际比较 0.0083251953125 m²/s，`1e-12/1e-10`。 |
| 热 [slab-heat-conduction-fe](../../authoring/mechanics/slab-heat-conduction-fe/) · 1<br>`nafems-t3-x80mm-t32s` | MOOSE 转述 NAFEMS T3。20 单元、0.25 s 时间步，核对边界、能量和插值。 | 80 mm、32 s 处公开点温 36.6 °C，`0/0.01`。 |
| 场与网格 [poisson-mesh-study](../../authoring/mechanics/poisson-mesh-study/) · 1<br>`unit-square-manufactured-poisson-three-level-study` | Gmsh、SciPy 提供工具。单位方形制造解 `sin(πx)sin(πy)`，三级网格重组方程，查零边界、残差和场误差。 | 固定比较仅取最细网格探针，`0.001/0`。 |
| 流固耦合 [turek-horn-fsi1](../../authoring/mechanics/turek-horn-fsi1/) · 1<br>`turek-hron-fsi1-published-steady-reference` | Turek–Hron 2006，DOI `10.1007/3-540-34596-5_15`，经 Nutils 9.1 示例转录，名义网格 4 mm。 | 梁尖位移 0.0227、0.8209 mm，阻力与升力 14.295、0.7638 N/m，`1e-6/0.03`。 |

平行板流的[节点检查](../../authoring/mechanics/poiseuille-channel-fe/check.py)对正向和负向偏差统一执行 `max(abs(速度−解析值)) ≤ 1e-10 m/s`。单个网格或单个点温不足以确定空间和时间收敛阶。FSI1 仅覆盖二维稳态，缺瞬态、材料散布及实体试验。

## 07 电网、储能与能源设备

| 组件与案例 | 接口与比较量 | 来源与项目判据 |
|---|---|---|
| [battery-dispatch](../../authoring/earth/battery-dispatch/) · 4<br>`idle-terminal-preserved`<br>`two-period-efficiency-arbitrage`<br>`renewable-surplus-charging`<br>`negative-wholesale-price` | 闲置、效率套利、余电、负价。检查功率平衡、充放电、荷电量递推与终值、购售电和成本。 | PyPSA 储能方程、SciPy MILP，项目手算小例，默认 `1e-8/1e-8`。 |
| [inverter-capability-limit](../../authoring/earth/inverter-capability-limit/) · 4<br>`active-priority-circle`<br>`reactive-priority-circle`<br>`charge-direction-and-active-priority`<br>`reactive-command-cannot-exceed-nameplate` | 检查有功或无功优先、充电符号和铭牌上限。输出满足能力圆，限幅状态与几何解一致。 | EPRI OpenDSS PVSystem 为背景，项目能力圆，默认 `1e-8/1e-8`。 |
| [ac-grid-storage-power-flow](../../authoring/earth/ac-grid-storage-power-flow/) · 1<br>`dispatch-profile-on-two-bus-feeder` | 将 −2、+1.62 kW 固定调度送入两母线网络。查快照收敛、含线损平衡、电压和平衡节点功率。 | pandapower AC、storage、sgen 接口，独立复功率方程，`2e-8/2e-5`。 |
| [storage-disabled-baseline](../../authoring/earth/storage-disabled-baseline/) · 2<br>`disabled-half-hour`<br>`disabled-reverse-flow` | 保留同一馈线、负荷和时钟，储能有功及无功置零；记录计及线损的电网交换量，覆盖反向送电。 | 以两母线复功率方程的高电压根复算电表功率，MW 用 `2e-10/1e-10`，时钟精确匹配。 |
| [storage-economic-comparison](../../authoring/earth/storage-economic-comparison/) · 2<br>`delayed-half-hour-meter`<br>`hourly-export-credit` | 同一结算价分别计算实际运行和停用基线。按区间将电表 MW 换算为 kWh，买卖分别计价；节省额为基线减运行费用。 | 用独立两母线解及手算电费逐段对照，含延迟限幅后的负节省额约 −64.0014 和分开计价的正节省额约 153.6092。内定 `1e-10/1e-10`，不含投资与寿命成本。 |
| [storage-cost-ceiling](../../authoring/earth/storage-cost-ceiling/) · 2<br>`exact-ceiling-with-export`<br>`over-ceiling-despite-saving` | 复核账单后按未舍入费用与含等号的上限比较。净费用 3.5 等于预算，通过；费用 6 比基线少 3，但超支 1，拒绝。 | 手算分时电量与购售费用，精确核对费用、预算、余额及判定。只回答是否超出电费预算。 |
| [pglib-ac-operating-point](../../authoring/earth/pglib-ac-operating-point/) · 2<br>`pglib-case5-ac-opf`<br>`pglib-case5-ac-power-flow` | PYPOWER 求解，检查母线注入、损耗和适用限值。最优潮流比较成本，固定潮流比较电压、相角、平衡机出力。 | PGLib v23.07 `case5_pjm` 的 `BASELINE.md` 取整目标 17552 美元/h，`0.2/0`。后者对照 pandapower，`2e-5/0`。 |

固定网络与已知小例只支持相应快照和目标值。缺不平衡网络、瞬态、保护配合及一般优化问题的全局最优证明。储能组合另查控制与热边界。

## 08 建筑与基础设施

| 组件与案例 | 来源、模型与交付 | 项目判据 |
|---|---|---|
| [ifc-space-inventory](../../authoring/building/ifc-space-inventory/) · 1<br>`two-space-area-inventory` | IfcOpenShell 重读 IFC4 夹具，检查空间标识、单位、正面积和空间数。 | 48、144 m² 分项内定 `1e-8/1e-10`，总计 192 m² 用 `1e-8/1e-9`。 |
| [heat-pump-control-policy](../../authoring/building/heat-pump-control-policy/) · 3<br>`occupied-proportional-modulation`<br>`full-capacity-clamp`<br>`setback-deadband` | BOPTEST 输入接口。项目设占用 20 °C、回退 17 °C、死区 0.3 °C、增益 0.5/°C。 | 手算设定值、压缩机、风机和泵控制序列，内定 `1e-9/1e-9`。 |
| [heat-pump-threshold-policy](../../authoring/building/heat-pump-threshold-policy/) · 1<br>`binary-occupied-and-setback-equality` | 占用 20 °C、回退 17 °C。严格低于目标才满功率开启，等于目标时关闭。 | 手列开关表，精确比较四个时刻的开关状态和开尔文设定值。 |
| [boptest-heat-pump-simulation](../../authoring/building/boptest-heat-pump-simulation/) · 1<br>`official-initialize-baseline-0-to-1800-seconds` | BOPTEST v0.8.0 `results_initialize_initial.csv` 的选定点。检查热量平衡、COP 及能量积分。 | 0 至 1800 s 的温度、压缩机功率、冷凝和蒸发热流、COP，`0.001/1e-6`。 |
| [energyplus-5zone-annual](../../authoring/building/energyplus-5zone-annual/) · 1<br>`official-five-zone-annual-run` | EnergyPlus 26.2.0 `5ZoneAirCooled.idf` 与 Chicago O’Hare TMY3。检查 8760 小时连续性与年度积分。 | 本地复跑年度电、热、冷量及小时抽点，`1e-5/1e-6`。官方提供模型。 |
| [bestest-600-910-energyplus](../../authoring/building/bestest-600-910-energyplus/) · 1<br>`same-tucson-weather-bestest-600-910` | BESTEST-GSR 固定 IDF 和同一 Tucson 天气。EnergyPlus 8.8 本地计算 600、910，另读 GSR 发布摘要和 OpenStudio 3.11 历史表。 | 版本、天气摘要、上游与历史汇总精确核对。本地年冷热量、温度范围及小时抽点默认 `1e-8/1e-8`。900 仅见于资料。 |
| [epanet-net1-hydraulics](../../authoring/building/epanet-net1-hydraulics/) · 1<br>`official-epanet-net1-daily-hydraulics` | EPANET `Net1.inp` 与上游 `tests/data/net1.out`。复核节点连续性、压力水头和 Hazen–Williams 损失。 | 0、43200、86400 s 的水头、压力、管流，`0.0002/1e-6`。 |

缺 BIM 拓扑到热区的完整转换、现场计量校准、管网运维及规范验收表。年度模型、管网和下文的一日闭环分别取证。

## 09 汽车、铁路、民航、航天与船舶

[longitudinal-balance](../../authoring/transport/longitudinal-balance/) · 2 例。`rotational-inertia-uphill` 按解析式核对 1100 kg 惯性质量、1248.0665 N 轮周力和 12480.665 J 正功；`braking-without-rotational-inertia` 核对 −380000 N 制动力对应零正功。资格比较器独立代入生成模型的系数，按 `math.isclose` 的 `1e-8/1e-12` 核对。汽车和铁路先各自提取质量，再调用模型生成器，分别由加速度求力、由力求加速度，均按段累计轮周正功。该模型不推定电池能量或实车表现。

| 分支、组件与案例 | 实际计算和参考来源 | 项目判据（加法界） |
|---|---|---|
| 汽车 [car-cycle-energy](../../authoring/transport/car-cycle-energy/) · 2<br>`epa-udds-compact-ev-flat-road`<br>`epa-udds-uphill-heavy-vehicle` | EPA UDDS 1 Hz 车速与 NREL 纵向模型资料。平路轻车和上坡重车共用循环，独立重读 mph 数据并换算、积分。 | 核对循环摘要、距离、驱动与回收能量、辅助耗能、峰值及可跟踪性，`1e-5/1e-8`。 |
| 铁路 [railway-running-time](../../authoring/transport/railway-running-time/) · 3<br>`flat-triangular-speed-profile`<br>`speed-capped-flat-run-with-cruise`<br>`constant-resistance-and-cruise` | 美国交通部 ROSA P 10808、79072 为背景，单区段匀加速、巡航和制动解析解，分别覆盖三角速度、限速与恒阻。 | 距离、运行时间、峰速、轮周牵引能量，`1e-5/1e-7`。 |
| 民航与航天 [thermal-cabin-equipment-bay](../../authoring/transport/thermal-cabin-equipment-bay/) · 各 1<br>`aircraft-cabin-heating-and-ventilation`<br>`spacecraft-equipment-bay-radiation-and-load-cycle` | 各自输入单节点热容模型。客舱取供热与通风，设备舱取辐射与负载周期。NASA 小卫星热控资料与 NIST 辐射常数，隐式中点方程独立求根。 | 温度历史、终温、时间与能量残差，`1e-6/1e-9`。客舱 1500 s，设备舱 900 s。 |
| 船舶 [ship-loading-hydrostatics](../../authoring/transport/ship-loading-hydrostatics/) · 2<br>`series60-parent-054-design-load`<br>`series60-parent-060-design-load` | Todd DTMB 1712 表 3 与 OpenNAOE 的同一 Series 60 母型型值，两种载荷。独立复合 Simpson 积分并迭代吃水。 | 核对排水量、吃水、水线面、初稳性及质量平衡等，`2e-6/2e-8`。 |

公开循环、型线和常数约束输入。这里交付的是模型推导量，缺实车能耗、列车信号与制动验证、客舱适航、在轨热试验和实船倾斜试验。

## 10 医疗、制药、食品与消费化学品

| 分支、组件与案例 | 数据和参考来源 | 项目判据 |
|---|---|---|
| 医疗交换 [fhir-r4-sampleddata-reader](../../authoring/health/fhir-r4-sampleddata-reader/) · 3<br>`official-fhir-r4-example-initial-window`<br>`official-fhir-r4-example-tail-window`<br>`constructed-interlaced-and-special-markers` | HL7 FHIR R4 Observation 示例首尾窗口及构造交错例。按维度、偏移和 `origin + raw × factor` 解码，保留 E/L/U 标记。 | 前两例 `1e-12/1e-12`，构造例 `1e-12/0`。 |
| 医疗采样 [mit-bih-ecg-playback](../../authoring/health/mit-bih-ecg-playback/) · 3<br>`initial-baseline`<br>`varying-waveform`<br>`record-tail` | PhysioNet MIT-BIH 1.0.0 `100.hea`、`100.dat` 与 WFDB 格式。按 360 Hz、零点 1024、增益 200 换算。 | 比较样本序号、导联、时轴、ADC 和波形，`1e-9/0`。 |
| 医疗信号 [mit-bih-ecg-signal-chain](../../authoring/health/mit-bih-ecg-signal-chain/) · 3<br>`normal-rhythm-30s`<br>`supraventricular-ectopy-30s`<br>`ventricular-ectopy-30s` | 调用回放，取 MLII，3600 点预热后评 10800 点。按 0.5/40 Hz 前端、±5 mV 16 位量化、0.35 mV 峰值检测，与 `100.atr` 逐搏匹配。 | 项目配对窗 80 ms。比较事件、匹配、误差及统计量，`1e-12/1e-12`。三个窗口预期多检/漏检依次 0/0、0/0、1/1。 |
| 制药 [dissolution-f2](../../authoring/health/dissolution-f2/) · 2<br>`published-dip1`<br>`identical-profile-reference` | `disprofas` 0.2.1 `dip1` 实测数据，两组各 6 片。独立按时间点均值重算相似因子，另以相同曲线为对照。 | f2 分别约 42.11196719 和 100，连同均值、均方差等比较，依次 `1e-10/1e-12`、`1e-12/0`。 |
| 食品 [food-nutrition-balance](../../authoring/health/food-nutrition-balance/) · 2<br>`sr-legacy-five-ingredient-batch`<br>`doubled-batch-scaling` | USDA FoodData Central SR Legacy 2018-04，按每 100 g 营养值和五种原料质量加权。 | 总质量、营养总量和每 100 g 值，双倍批量保持归一值，`1e-6/1e-12`。 |
| 消费化学品 [aqueous-mix-fill](../../authoring/health/aqueous-mix-fill/) · 2<br>`aqueous-batch-theoretical-fill`<br>`exact-three-fill-boundary` | NIST SI 体积与换算资料，项目假定均匀、无损耗。质量手算例与正好三瓶边界。 | 对照总量、活性物质量、单瓶量、整瓶数和余量，`1e-10/1e-12`。 |

FHIR 示例和 ECG 采样分别验证，医疗组合没有调用 FHIR。固定信号窗、描述性 f2、配方账目和理论灌装各有边界。临床效能、生物等效性、食品加工损耗、化学稳定性、工艺窗口与批次放行均缺专门证据。

## 11 环境、农业、资源与地理信息

| 分支、组件与案例 | 输入、参考和检查量 | 项目判据 |
|---|---|---|
| 环境监测 [paqmon-sensor-calibration](../../authoring/health/paqmon-sensor-calibration/) · 2<br>`pa25-m1-block-b1`<br>`pa10-n48-block-b2` | PAQMON Bor 2025，Zenodo `10.5281/zenodo.23077840`。M1 的 PM2.5 取 B1 的 309 对，N48 的 PM10 取 B2 的 522 对。 | 对照独立 NumPy 回归系数、协方差、残差、R²、预测标准误等，`1e-8/1e-10`。 |
| 环境留出 [paqmon-holdout-calibration](../../authoring/health/paqmon-holdout-calibration/) · 2<br>`pm25-m1-independent-b2`<br>`pm10-n48-independent-b2` | 同源 CSV，两例均以 B1 训练、后续 B2 留出。重查窗口无交叠，采用 Newey–West 协方差。 | 核对训练、逐点预测和区间、偏差、MAE、RMSE、最大误差与覆盖率，`1e-8/1e-10`。 |
| 农业 [fao56-reference-eto](../../authoring/earth/fao56-reference-eto/) · 3<br>`fao56-example-18-uccle-daily`<br>`zero-radiation-polar-night`<br>`negative-daily-net-eto-retained` | FAO-56 第 4 章例 18 的取整值 3.9 mm/day 及气象中间量，另有极夜和负净值代数例。检查蒸气压、净辐射及日尺度方程。 | 依次 `0.06/0.002`、默认 `0.01/1e-4`、`1e-9/1e-4`（相对项默认）。负值约 −0.0571528 mm/day 须保留。 |
| 水资源 [reservoir-water-balance](../../authoring/earth/reservoir-water-balance/) · 2<br>`capacity-overflow-with-rain-and-evaporation`<br>`one-hour-continuity` | HEC-HMS 水库连续方程。将流率和日雨蒸量换算成分时体积，检查容量、最低库容和溢流。 | 手算六小时溢流与一小时连续性，默认 `1e-7/1e-10`。 |
| 资源分配 [water-allocation-plan](../../authoring/earth/water-allocation-plan/) · 2<br>`lexicographic-priority-then-cost`<br>`unreachable-high-priority-demand` | SciPy 线性规划和 OR-Tools 最小费用流资料。先逐级满足需求，再比成本。第二例有高优先级需求不可达。 | 手算各级供水、逐边分配与总成本，默认 `1e-7/1e-9`。 |
| 地下热输运 [stallman-heat-column](../../authoring/earth/stallman-heat-column/) · 1<br>`surface-boundary-and-downward-advection` | Stallman 1965，DOI `10.1029/JZ070i012p02821`，USGS `ex-gwt-stallman` 参数。 | 直接求闭式解，核对表面周期边界、向下对流及深度温度，`1e-8/1e-8`（相对项默认）。 |
| 数值热柱 [modflow-heat-column](../../authoring/earth/modflow-heat-column/) · 1<br>`usgs-ex-gwt-stallman-600-periods` | USGS MODFLOW 6.6.1，另次运行由 FloPy 3.10.0 读取。检查 72000 条记录结构，比较 600 期每期 8 层及 284349600 s 的 120 层剖面。 | `1e-8/0` °C 用于复现，取自求解收敛量级与边界精度。解析差异单列，未设解析误差验收线。 |
| GIS 投影 [france-lambert93-reprojection](../../authoring/earth/france-lambert93-reprojection/) · 1<br>`natural-earth-metropolitan-france-to-lambert93` | Natural Earth v5.1.2、EPSG:2154、OGR/Fiona 转换参考。查 GeoPackage、XY 顺序、法国本土范围及 Lille、Lyon、Paris。 | 1 个面要素、3 个点。城市坐标 `0.05/0` m，边界同值内定。 |
| GIS 测地 [wgs84-geodesic-polygon-area](../../authoring/earth/wgs84-geodesic-polygon-area/) · 2<br>`one-degree-equatorial-square`<br>`published-antarctic-polygon` | WGS84 赤道方形用 pyproj/PROJ 独立计算，南极多边形取 GeographicLib 公开例。比较面积、周长、顶点数及椭球。 | 依次默认 `1e-5/1e-10`、`0.1/1e-9`。绝对项分别沿用 m² 或 m。 |

FAO 的[检查代码](../../authoring/earth/fao56-reference-eto/check.py)要求实际蒸气压非负，并复算带符号的 ETo。第三例明确要求负值。水量、分配、农业和空间转换各有独立输入，缺流域联算、作物实测和跨站点外推证据。投影数值吻合也不能提高原始地理数据的位置精度。

### 两日配水

合成工况为两天各需水 10 m³，初始库容中有 10 m³ 可用水，取水成本为每立方米 1，外购充足。第一天外购单价为 3，第二天为 `p`。无额外入流、损耗或跨库调水。已购水回执是固定事实，脚本不触发实际采购。

| 组件与案例 | 输入、交付与判据 | 来源与界限 |
|---|---|---|
| [water-horizon-model](../../authoring/earth/water-horizon-model/) · 2<br>`shared-reservoir-two-days`<br>`first-day-already-purchased` | 复用分级配水与水库连续方程，核对两日共享库存。首日外购 10、次日取库水 10，成本 40。已有首日回执时外购量上下界都为 10。 | 对照手算方案及约束；资格对库存 `[10,10,0]` 使用 `1e-9/1e-9`，方案和首日购买界精确匹配。 |
| [water-exchange-certificate](../../authoring/earth/water-exchange-certificate/) · 2<br>`exchange-threshold`<br>`receipt-removes-substitution` | 首日用库水成本 `10 + 10p`，次日用库水成本 40。次日用库水最优的条件原为 `p ≥ 3`，首日外购已执行后变为 `p ≥ 1`。 | 对照可行顶点的有理数仿射成本，独立按每立方米节省额核对。条件仅涉及给定的固定方案。 |
| [water-price-proof](../../authoring/earth/water-price-proof/) · 3<br>`entirely-above-threshold`<br>`quantifier-split`<br>`equal-marginal-price` | 对 `[4,7]` 全段成立；对 `[2,5]`，`p = 2` 时有成本 30 的反例，全称判定为 `fail`，实际价格下是否最优仍为 `unknown`。`p = 3` 的等价方案否定唯一性，不否定最优性。 | 复核上游证书和区间端点、折点，精确对照手算结论。无价格分布假设，不作价格预测。 |

## 12 软件、AI、数据与数字服务

| 分支、组件与案例 | 来源与交付 | 精确判据 |
|---|---|---|
| 执行 [python-process-runner](../../authoring/core/python-process-runner/) · 1<br>`isolated-standard-library-call` | Python `subprocess`、`importlib.metadata`，固定入口在临时目录完成整数乘法。 | 值为 42，入口摘要、解释器及依赖版本与请求一致。 |
| 独立程序 [python-offline-product](../../authoring/core/python-offline-product/) · 2<br>`standalone-arithmetic`<br>`nested-embedded-coefficient` | 固定构建请求与具名源码树，交付含许可、清单及入口的 `.pyz`。 | 核对文件内容及成员、摘要，独立运行得到 22 和 −28。两例仅验证标准库打包与执行，纵向模型的物理判据另查。 |
| 软件构建 [roman-wheel](../../authoring/digital/roman-wheel/) · 2<br>`encode-v1`<br>`roundtrip-v2` | Python wheel 规范、Exercism 罗马数字语料。核查包成员与 RECORD，安装后检验 v1 编码、v2 往返。 | 版本、编码、解码、27 个规范样例计数与预期 wheel 摘要。 |
| 数字服务 [roman-local-service](../../authoring/digital/roman-local-service/) · 1<br>`local-version-upgrade-and-restore` | 分两次调用上项生成 `previous` 和 `candidate`，验证字节后离线安装，回环 HTTP 探测。 | 版本 1→2→1，健康与编码均 200，解码 404→200→404，`MCMXCIV` 对应 1994。 |
| 数据 [survey-data-product](../../authoring/digital/survey-data-product/) · 2<br>`inventory-and-missingness`<br>`radiation-joined-by-site` | Software Carpentry `sql-novice-survey` 四份 CSV。检查 SQLite 完整性、外键与 SQL 报表，直接读 CSV 独立统计。 | 核对来源和数据库摘要、表计数、缺失人员 2 行、缺失日期 1 行与站点辐射汇总。 |
| AI [digit-centroid-model](../../authoring/digital/digit-centroid-model/) · 1<br>`uci-optdigits-heldout-reference` | UCI Optdigits 固定训练与测试分区，按类别均值和平方距离重算全部分类。 | 训练 3823 条、测试 1797 条、正确 1606 条。核对预测、混淆矩阵、准确率、中心和模型字节。 |

回滚只覆盖本地版本切换。缺生产负载、服务连续性、跨版本数据迁移、模型漂移与其他人群泛化证据。

## 五个跨领域组合

下列链条按实际调用顺序书写，省略共用的 Python 进程。固定案例约束组合最终结果，上游的运行检查随调用执行，上游自己的固定案例另行计数。

### 工业智能设备

[industrial-device](../../authoring/integration/industrial-device/) · 4 例。准备 256 种输入 → `dual-pump-interlock` 一次 RTL 仿真 → 每拍按模拟状态查命令表 → 双电机、定排量泵、热容、水箱和遥测。拍首读液位与温度，拍末结算 L/s 对应的供液量、滑行和温升。许可、液位或看门狗异常全局锁存，过热逐泵锁存，解除后须复位。未调用 PCB、ASIC 或独立电机案例。

依据 MathWorks 直流电机和定排量泵模型、Modelica 热元件。项目用矩阵指数复核轨迹，另按手算命令和每拍 1024 子步 RK4 固定全结果，`1e-9/1e-9`。逐拍溢出或供液不足拒绝，单独丢遥测为未知。缺真实扬程、驱动板与现场实时性证据。

| 案例 | 预期的 `assessment.integration` |
|---|---|
| `hysteresis-coast-restart` | `pass`，命令 3、3、0、0、3，覆盖滑行重启。 |
| `interlock-sensor-watchdog-recovery` | `unknown`，水箱通过，遥测有缺口。 |
| `thermal-isolation-hot-reset` | `pass`，核对逐泵热隔离和热态复位逻辑。 |
| `capacity-breach-and-unserved-draw` | `rejected`，溢出或供液不足。 |

### 储能与电网设备

[storage-inverter-grid](../../authoring/earth/storage-inverter-grid/) · 4 例。`battery-dispatch` → `inverter-capability-limit` → 延迟、故障和可用电量约束 → `ac-grid-storage-power-flow`。向母线注入的 P/Q 为正，时钟秒数须等于调度小时数乘 3600，绝对误差至多 `1e-9` s。按实际功率重算荷电量和损耗驱动的单节点温度，检查终值、控制、热限、电压及线路负载。

依据 PyPSA、pandapower，项目另用能力圆、热平衡和两母线高电压解验证。每段首尾温度须严格低于上限，母线电压在规定闭区间内，线路负载率至多 100%，控制器无跳闸。荷电量上下界和期末目标允许 `1e-8` kWh 绝对偏差。上述条件全部满足才通过。另对完整轨迹数值用 `1e-8/5e-6` 比较，状态精确匹配。局限于平衡串联馈线、等间隔快照及拍首保护，缺暂态和现场保护配合。

| 案例 | 预期的 `status` |
|---|---|
| `two-interval-dispatch-inverter-network` | `pass`，一小时两段，荷电量 0→1.8→0 kWh。 |
| `half-hour-delay-capability-energy-guard` | `pass`，半小时延迟与限幅后 0→0→0.6→0 kWh。 |
| `sensor-loss-latches` | `rejected`，测量恢复后仍闭锁，终值不达标。 |
| `sampled-overtemperature-trip` | `rejected`，热限越界，下一拍跳闸。 |

### 建筑能源系统

[boptest-building-energy-closed-loop](../../authoring/building/boptest-building-energy-closed-loop/) · 2 例 `same-day-ifc-baseline-feedback-clock-fault`、`same-day-threshold-feedback-clock-fault`。调用 `ifc-space-inventory` 得到 192 m²。按额外输入 `policy` 分别选比例或阈值策略，核对代码摘要，与 `boptest-heat-pump-simulation` 的 FMU 在同一 FMI 仿真内逐步反馈。IFC 面积只用于归一化。BOPTEST v0.8.0 自带 Brussels 天气，每例三次独立初始化，各 86400 s，步长 900 s。占用期 08:00 至 18:00，舒适度累计超出 20–26 °C 范围的 K·h。

项目本地复跑参考按 `1e-6/1e-7` 比较用电、单位面积用电、占用不适积分与拒收数。基线、反馈、时钟故障用电，比例策略分别约 75.519、31.355、35.780 kWh，阈值策略分别约 75.519、38.016、38.922 kWh，均拒收 0、0、56 次。故障从 10:00 起偏移 −900 s，过期超过 300 s 时保持上次有效读数。两种策略分别取证，不能据一天的能耗差作全年节能承诺，缺现场占用、空间热拓扑与气象校准。

### 医疗设备软件与硬件

[medical-device](../../authoring/integration/medical-device/) · 5 例。`mit-bih-ecg-playback` 在 `mit-bih-ecg-signal-chain` 内采样，组合接收检测结果并模拟 `ecg-link/1` 的供电、帧、告警及恢复。依据 MIT-BIH 100、WFDB、TI SLLSE11H §7.3 和 SBAS473F 表 7-1。器件资料给出 3.0–3.6 V 与选定档位 2 mV/码。项目要求整个量化区间落在界内，全窗零饱和、零多检、零漏检且 30 帧齐全。错序、丢帧、版本、CRC 或供电异常均锁存，连续两帧正常并由操作员当帧确认才恢复。

电源码中心上下各 1 mV 都要合格，所以仅接受 1501 至 1799，1500 和 1800 落在不确定边界。按手定状态表、逐位 CRC 与独立事件参考对照，规范化 JSON 全量精确相等。恢复保留历史丢帧。`freeze.json` 的 `scope` 仅写 `medical-device`，具体范围见[协议](../../authoring/integration/medical-device/PROTOCOL.md)及规格的 `verification`。缺真实收发器与供电测试、临床样本扩展和风险验证。

| 案例 | 预期的 `assessment.integration` 及原因 |
|---|---|
| `clean-link` | `pass`，36 个事件配对，30 帧交付。 |
| `power-and-link-restore` | `rejected`，恢复通过，历史交付有缺口。 |
| `measurement-mismatch` | `rejected`，帧交付通过，事件比较失败。 |
| `operator-confirmation-pending` | `rejected`，恢复子项为 `waiting`。 |
| `terminal-corruption` | `rejected`，末帧电源和 CRC 异常，恢复失败。 |

### 科学仪器

[scientific-instrument](../../authoring/integration/scientific-instrument/) · 4 例。仪器分别接收协议 `request`、模型 `model` 和观测 `observations`。固定案例逐口提供材料；组合时后两项可从 `paqmon-holdout-calibration` 的报告投影，也可沿用先前模型更换时窗。仪器核对传感器、单位、关系、适用范围和来源，使用模型的系数与不确定度。项目模拟每分钟启停的采样泵、逐小时质量积分器和 3.3 V ADC，按码区间中点解码。PAQMON Bor 2025 的 B1 拟合，B2 连取三小时，保留时间与 CSV 摘要。依据 Zenodo `10.5281/zenodo.23077840`、CTMS、Analog Devices MT-001。参考用 50 位 Decimal、滞后 24 的 HAC 协方差、角冲量及量化区间独立推导。

合并拟合、残差、体积、增益与量化标准不确定度，按估计值上下各 `1.96 × 合成标准不确定度` 判单点覆盖。三点均有效且均覆盖才通过。浮点全结果 `1e-11/1e-11`，整数、状态和缺值精确匹配。该倍数是项目近似预测带，不能推断三点联合覆盖率。缺真实泵、ADC、采样代表性与计量溯源链。

| 案例 | 预期的 `decision` |
|---|---|
| `m1-duty-cycle` | `pass`，3 个有效点全部覆盖。 |
| `n48-reference-miss` | `rejected`，3 个有效点只覆盖 2 个。 |
| `m1-range` | `unknown`，超训练范围点停报，另两点覆盖。 |
| `m1-pump-adc-recovery` | `rejected`，泵或 ADC 异常，恢复后仅 1 个有效点。 |

## 按覆盖矩阵复查生命周期

| 节点 | 现有材料能支持的判断 | 缺口或适用条件 |
|---|---|---|
| 目标和边界 | 按各节主张及冻结 `scope` 确定对象和指标。 | 范围名过短时须回到规格与协议，尤其是医疗组合。 |
| 输入材料与假设 | `request`、资源及摘要固定工况、数据窗口或构建输入。 | 合成参数和公开样本的代表性仍需实测。 |
| 结构或过程分解 | `engineering-study` 有需求分配，五个组合列出调用及内部模型。 | 单公式和单构建例只分解到算法或工序，缺产品级架构。 |
| 接口闭合 | 量纲、时钟、符号、版本、编码和异常状态按各分支检查。 | 跨组件同领域不自动构成调用链，硬件接口需实物联调。 |
| 方案比较 | 有限方案支配、调度优先级、基线与反馈等有明确比较对象。 | 固定参考复现只判断吻合度。单一工况没有备选设计排序。 |
| 可执行模型或构建计划 | 每项都有绑定入口，组合另有准备和接收步骤。 | 源码和清单只能确认设计，运行环境须与实际回执核对。 |
| 独立验证 | 各节给出解析、手算、数据标注、跨实现或复跑来源。 | 同引擎复跑缺外部真值，抽点比较缺全场独立参考。 |
| 运行或交付 | 交付形态包括数值、轨迹、检查表、制造文件、数据库、模型及软件包。 | 逐例是否交付需查产物与执行记录，现场验收另计。 |
| 证据包 | 可用修订、案例、输入、参考摘要关联提案、计划、执行和评估图。 | 需逐项目核对导出根、依赖、回执和产物，单独发布不能代替评估。 |
| 变更、恢复和后续反馈 | 需求影响、板卡修订、软件回滚、控制闭锁、帧恢复和时钟故障各有实例。 | 静态解析例没有在线恢复过程。长期监控、重新标定与变更后全链回归仍缺证据。 |
