# 纵向受力与轮周正功模型

给出实际质量 `mass_kg` 和旋转等效质量 `rotating_mass_kg`，可以生成一份与速度曲线无关的模型。一个求解器给定加速度，算需要多大的轮周力；另一个求解器给定轮周力，算能获得多大的加速度。两者逐段按同一规则计算机械功。

## 模型交付

`urn:noema:component:longitudinal-balance:3.0.0` 的输入是 `LongitudinalMassProperties`，须声明 `protocol: "constant-mass"`。正式端口 `report` 的概念为 `LongitudinalBalanceModel`，`report.value` 对应本地 `run.py` 返回的 `result`。其中 `variables` 给出符号、单位、含义和已绑定的量值，`relations` 给出关系，`assumptions` 和 `sources` 给出假设和依据。模型可以独立序列化。`exports.balance` 提供同一修订的标准库实现 [balance.py](resources/balance.py)。

`source` 输出端口从 `/value/source` 取得 `PythonZipSourceTree`。其中包括已绑定参数的 `model.json`、原样的求解器、JSON 命令入口、许可和逐文件摘要。它可直接接到 [Python 构建组件](../../core/python-offline-product/README.md)，不要求汽车或铁路工况。原始实现另可通过 `discover` 中本修订的 `delivery` 项交付到空目录；其中的 `resources/model.json` 是未绑定的模板，不能冒充某次计算生成的模型。

在本目录用 Python 运行以下示例，即可独立得到轮周力、加速度、有符号功和正功：

```python
from runpy import run_path

generate = run_path("run.py")["run"]
model = generate({"request": {"mass_kg": 1000, "rotating_mass_kg": 100}}, {})["result"]
Balance = run_path("resources/balance.py")["Balance"]
balance = Balance(model)
force = balance.wheel_force(1, 50, 0.01)          # 1248.0665 N
acceleration = balance.acceleration(force, 50, 0.01)  # 1 m/s2
signed, positive = balance.wheel_work(force, 10)   # 12480.665 J each
```

## 计算边界

- 实际质量 `m` 严格为正，旋转等效质量 `mr` 非负，单位均为 kg。惯性质量 `M = m + mr`。重力 `G = m*g` 只用实际质量，取标准重力加速度 `g = 9.80665 m/s2`。
- 选前进方向为正，`F = M*a + R + G*s`。`F` 为轮周力（N），`a` 为加速度（m/s2），`R` 为不含坡道分量的阻力（N），`s` 为上坡取正的无量纲重力投影。调用者决定阻力模型与坡度近似。
- 每段前进距离 `dx` 非负，以段内代表力算 `W = F*dx`，再累加 `W_pos = max(0, W)`，单位 J。制动负功不能冲抵此前的轮周正功；电池能量另算。
- 连续进料或排料超出模型范围。`continuous-mass-flow` 不能接到这个输入；即使绕过选路，把 `mass_flow_kg_s` 传给生成器或单段程序也会被拒绝。不把改变质量当作惯性质量修正，更不沿用恒质量资格。

受力来自沿路径的牛顿第二定律，功来自恒力沿位移做功。标准重力取值、车辆和铁路建模背景见 [model.json](resources/model.json) 的 `sources`。[cases.json](cases.json) 是解析代入，不是车辆实测标定。`check.py` 与 `oracle.py` 分别核对模型和固定工况，不导入计算实现。

## 下游绑定

汽车和铁路分别由 `prepare.py` 提取质量，`n:Invoke` 每次计算调用一次模型生成器，取 `report.value` 作为 `inputs.balance`；`inputs.request` 保留各自的原始问题。两者只导入 `exports.balance`，在循环中复用同一个 `Balance` 实例。`model.json` 只在上游生成时读取。

在本目录运行 `python3 -B -m unittest discover -v`。跨组件测试还会移除模型、关系及导出文件，改变单位、系数和实现，核对两端的拒绝与独立校验。
