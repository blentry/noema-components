# 采样定位与独立控制器

本组只做仿真。每台装置用一个固定控制器覆盖给定的有限工况，启动时将物理状态和控制器状态清零。每拍只向控制器提供当前时刻、当前参考、驱动侧位置和它自己的内部状态。扰动、实际惯量、负载侧真值与未来轨迹只在试验台使用。

## 从物理量到控制器

| 装置 | 工程输入概念 | 状态顺序 | 施力位置和量纲 |
| --- | --- | --- | --- |
| [直线台](motion-linear/cases.json) | `LinearPositionTable` | 位移、速度 | 驱动力与脉冲共同作用于滑台，单位 N，位移用 m |
| [刚性旋转台](motion-rotary/cases.json) | `RigidRotaryStage` | 转角、角速度 | 两个转矩共同作用于转子，单位 N m，转角用 rad |
| [柔性旋转台](motion-transmission/cases.json) | `CompliantRotaryStage` | 驱动角、驱动角速度、负载角、负载角速度 | 命令转矩施加于驱动侧，扰动转矩施加于负载侧，正方向一致 |

概念前缀为 `urn:noema:concept:`。给出相应案例的 `request` 并请求 `MotionVerificationReport`，可从 [motion_study.py](../../tools/motion_study.py) 查看带判定的完整调用。三种动力学各自交付两个独立投影。

- `MotionDesignRequest` 提供标称模型、采样周期、限幅和设计权重。它不包含工况数组。
- `MotionBench` 提供采样周期、步数、执行器边界、评分阈值与逐工况模型。另给 `MotionController` 时可以直接检验已有控制律。

模型约定为 `dx/dt = A x + b u + e d`，`u` 是实际命令，`d` 是另行注入的脉冲。`sense` 和 `load` 是两个行向量。前者乘以状态给出唯一传感器测量，后者给出评分所需的位置。柔性台的轴传输转矩为 `k (theta_m - theta_l) + c (omega_m - omega_l)`，分别从驱动侧扣除、向负载侧添加。角度连续展开，假设无传动比、齿隙及干摩擦。

## 设计和证据

[通用设计](motion-design/run.py) 对标称模型做零阶保持离散化，得到 `F, G`。位置常值参考用单位负载位置的平衡解作前馈。离散 LQR 状态惩罚为 `diag(q)`，命令惩罚归一到 1。用对偶 Riccati 方程求预测协方差和当拍位置修正增益。`diag(w)` 是相对于单位传感器方差的调节参数，题面采用精确位置采样。设计与检查分别使用 Riccati 求解和闭环矩阵恒等式，检查器还核对每个基向量上的控制律。

控制器的输入向量 `v` 为 `[reference, measured_position]`。状态 `z` 从零开始，程序计算 `u = clip(C z + D v, -limit, limit)`，再返回 `z_next = A z + B v` 与 `u`。预测按线性限幅前命令展开，实际被控对象收到限幅后命令。此设计未加入抗积分饱和或执行器动态，标称闭环极点的适用范围限于未限幅线性模型。改变周期、单位、测量条件或工况需要重新核验。

直线台采用 `q=[160000,784]`，刚性旋转台采用 `q=[196,0.64]`。两台都把位置和速度的观测器过程权重设为 `[0.0001,10000]`。柔性台对驱动角的直接惩罚取零，给负载角和两侧速度分配代价，取 `q=[0,0.25,36,0.36]`，两对状态都沿用上述观测器权重。这些值是按公开的标称模型和边界试算选择的固定候选，未证明最优。

[闭环回放](motion-verify/run.py) 用离散化矩阵逐拍推进。[独立实现](motion-verify/check.py) 用标准库 RK4 对连续动力学的每个基向量积分，每拍分 32 个子步，独立构造转移并复算全部命令、负载轨迹和指标。数值核对用绝对容差 `2e-9` 和相对容差 `2e-8`，判定必须相同。成品复查会另外运行部署的 `controller.py`。

从零时刻到最终边界均计分。命令采样于区间左端并保持一拍，脉冲区间左闭右开。对有符号参考 `r` 和负载位置 `y`，超调比例取 `max(0,max(y/r-1))`。调节时间取此后一直留在相对误差 2% 带内的首个采样时刻，未达到用 `null`。稳态误差取末尾 0.2 秒含两端的最大绝对相对误差。各指标上限均含等号。判定 `urn:noema:relation:meets-position-limits` 只涉及这一份固定控制器和本次列出的试验，未涵盖采样间峰值、连续参数区间和实物性能。

## 已有控制程序

带时变参考整形或按限幅后指令更新内部状态的控制器，可能无法等价表示为固定矩阵。`motion-verify` 的 `6.0.1` 修订提供 [bench 交付组](motion-verify/USAGE.md)。通过 `discover` 取得实现 IRI，再由 `deliver` 在本机还原代码和工况结构。图内 `run` 的输入仍是 `MotionBench` 和 `MotionController`，本地调用可以直接用控制器的 `init` 和 `step`。

```python
evaluate = bench(request)
report = evaluate(init, step)
verified = verify_program(request, init, step, report)
```

`bench` 固定一次工况并为每个对象建立一次离散转移。调参时可反复调用 `evaluate`，各工况重新初始化。传给 `step` 的只有控制器状态、当前时间、参考和驱动侧测量值。程序实际返回的指令原样计分，超限会留下失败证据。`verified` 只说明独立积分与报告一致，性能是否达标另看 `report["decision"]`。本地回放应同时保存程序和工况摘要，程序的确定性、信息来源及适用性仍须逐项核查。

## 重放

在组件仓中使用含本批核心的解释器和提供 `mechanics` 环境的 `NOEMA_RUNTIME`，以空工程和已收录的库运行下列命令。

```bash
../noema/.venv/bin/python -B tools/motion_study.py "$PROJECT" "$LIBRARY"
/usr/bin/python3 -I -S -B "$PROJECT/A/product/verify.py"
/usr/bin/python3 -I -S -B "$PROJECT/B/product/verify.py"
/usr/bin/python3 -I -S -B "$PROJECT/C/product/verify.py" incumbent
/usr/bin/python3 -I -S -B "$PROJECT/C/product/verify.py" rigid
/usr/bin/python3 -I -S -B "$PROJECT/C/product/verify.py"
```

设计和模拟环境为 CPython 3.12.3、NumPy 2.5.5、SciPy 1.18.1。每台的 `product` 目录可独立搬移。部署和复查只需 Python 3.12 标准库。`controller.py` 暴露 `state = init()` 和 `state, command = step(state, time_s, reference, measured_position)`。`model.json`、`design.json`、`controller.json`、`environment.json`、`report.json`、`traces.json` 和 `independent.json` 记录具体模型与单位、固定参数、环境、原始样本和复查。`motion.json` 汇总五次工程回执，`motion/<题名>/evidence` 存放逐题导出包。

在柔性台上，`incumbent` 使用原样交付的[指定刚性控制器](motion-transmission/incumbent.py)，`rigid` 使用本次生成的刚性旋转台程序。两者均在相同的三份工况上检查。两项预期命题判定均为 `fail`，表示控制器超过限值。独立重放成功时程序退出码仍为零。重载工况可复现指定程序约 43.54% 的超调和刚性旋转台程序约 39.05% 的超调。换成四状态设计后，该工况超调约为 0.335%，调节时间为 0.43 秒。
