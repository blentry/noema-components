# 有界线性模型、候选与证明

两个 `6.0.0` 修订共享同一份 [linear_model.py](linear_model.py) 语法，不共享求解逻辑。领域制作者声明 `dependencies` 中的 `finite-linear-solve` 为 `urn:noema:component:finite-linear-solve:6.0.0`，并设 `imports: {"finite-linear-solve":["model"]}`。离线 runner 将导出的文件放在与领域入口同级的 `../finite-linear-solve/`。模型文件仅用 Python 标准库。

```python
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "finite-linear-solve"))
from linear_model import program, row, variable

model = program(
    {"z": variable(1, 8, "m")},
    {"cap": row({"z": 3}, "<=", 10, "m")},
    {"z": -2},
    unit="credit",
    offset=8,
)
```

`variable(lower, upper, unit, domain="continuous")` 的另一种域为 `integer`。上下界均有限、闭合，固定量可用相等的上下界。`row(terms, sense, rhs, unit)` 支持 `<=`、`=`、`>=`。`program(variables, constraints, terms, *, unit, offset=0)` 最小化仿射成本。每行、每个变量和目标均声明单位，系数含义为行单位或目标单位除以变量单位。建模者负责量纲换算以及整数域是否代表现实可选行动。数值可用整数、有限十进制数、`"a/b"`；`rational(value)` 按十进制文本读为 `Fraction`，`number(fraction)` 转回整数或分数字符串。

组合时使用 `urn:noema:concept:` 前缀：领域产出 `FiniteLinearProgram`，求解器接到 `request`，把 `report.value` 投影到 `FiniteLinearCandidate`。求解器用 SciPy HiGHS 分别处理原模型与连续松弛，重建的有理数不保证满足原模型。无候选也不能证明不可行。模型与候选直接交给 [finite-linear-proof](../finite-linear-proof/) 的 `request`、`candidate`，交付 `FiniteLinearProof`。候选也可以是外部提供的值：

```json
{"point":{"z":"10/3"},"cost":"4/3","dual":{"cap":"-2/3"}}
```

候选的 `point` 须完整，`cost` 是要核对的成本。`dual` 可省；提供时每一约束有一个乘子，未用行填 0。还可给 `alternative`（相同变量表的另一个点）作为反例。具体输入见 [求解案例](cases.json) 与 [证明案例](../finite-linear-proof/cases.json)。
