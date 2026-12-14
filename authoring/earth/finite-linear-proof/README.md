# 有界线性候选的独立证明

按[模型约定](../finite-linear-solve/README.md)给出问题和候选。这里不导入 SciPy 或求解器，精确复算下列五个判断。`adopt` 取 `["urn:noema:component:finite-linear-proof:6.0.0"]`；各 `decide` 采用 `scope: "urn:noema:scope:bounded-linear"` 和 `urn:noema:relation:` 前缀。模型参数为 `model`，候选参数为 `candidate`。`report.value` 每项内有独立的 `verdict`。

`feasible` 和 `optimal` 用 `{"port":"candidate","pointer":"/point"}` 将候选点纳入命题。证明输入仍保留成本、乘子和反例。固定案例 `feasible-without-bound` 与 `strict-counterexample` 都询问同一模型中的 `z=2`。补充 `z=3` 后，最优性从 `unknown` 变为 `fail`，可行性仍为 `pass`。成本一致性和松弛下界核查使用整份候选材料。

| 关系 | 路径末段 | 依据 |
| --- | --- | --- |
| `feasible` | `feasible` | 每一变量的区间、整数域及每一行，逐项列出违反处。 |
| `cost-consistent` | `cost` | 复算的仿射目标是否与声明值相等。不可行点也可算对账。 |
| `relaxation-bound` | `lower_bound` | 乘子与原模型推导的连续下界，不采信自报界。 |
| `integer-cost` | `integer_cost` | 常量含固定项为整数，所有可变非零项都是整数系数乘整数变量。此项仅依赖 `model`。 |
| `optimal` | `optimal` | 不可行即否；可行且账目一致、达到有效下界即是；另一个可行点严格便宜即可否定。其余未知。 |

最小化 `c*x+k`，行 `A*x` 与 `b` 比较，盒界 `l<=x<=u`。取 `>=` 行的乘子非负，`<=` 行非正，等式自由。任意可行点都有 `y*A*x>=y*b`。写 `r=c-y*A`，则

```
c*x+k >= y*b+k + sum(min(r_i*l_i, r_i*u_i)) = L
```

这对连续松弛已成立，不需要乘子达到最优。若已独立证实成本为整数，原问题可将 `L` 加强到 `ceil(L)`。缺乘子、符号错误、整数性未证明而存在间隙，都不能把可行成本当作最优。整性判据只是充分条件，不推演任意行组合；缺少候选也不证明不可行。固定参考验证有限实例，不外推到模型外的物理假设。方法背景：Boyd 与 Vandenberghe《Convex Optimization》第 5 章，具体符号及证明如上。
