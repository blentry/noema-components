# 整批订单：自制还是外包

本算例的约定（`urn:noema:example:factory:make-or-buy-whole-batches`）是单期交付同质整批订单。自制每批需要 2 小时、成本 1；外包每批成本 2、不占厂内工时且保证到货。没有库存、拆批、超交和欠交。`order_batches` 是正整数批数，`available_hours` 是非负整数小时，`credit` 是算例记账单位，不对应具体货币。

`make`、`buy` 都是非负整数批数。订单行固定 `make + buy = order_batches`，工时行限制 `2 * make <= available_hours`，最小化 `make + 2 * buy`。领域检查器按两条生产途径独立核对每列的交付、工时和成本，核查单位、界和整数性。两个[固定参考](cases.json)只检验建模；不由建模器自证最优。

和[配水](../water-horizon-model/)一样，模型交给[通用求解器](../finite-linear-solve/)产生候选，再由[独立证明器](../finite-linear-proof/)检查。此处整批交付不能用连续量代替：两批订单、三小时的松弛解 `(3/2, 1/2)` 成本 `5/2`，违反两个整数域。整批成本为整数，所以下界可加强到 3；自制一批外包一批达到 3。改为四小时可全部自制，成本 2 直接达到下界。这些判断不证明真实外包履约或现场产能。

在组件仓运行 `../noema/.venv/bin/python -B tools/campaign/factory_study.py <空工程> <已收录库>`，须有 `NOEMA_RUNTIME` 对应的 `grid` 环境。首题通过 `advance` 给出订单和最优性问题，采信 `finite-linear-proof:6.0.0` 的有理数证明。第二题以 `base` 引用首题回执，`change` 只替换订单中的工时。`factory.json` 汇总回执，`factory/` 保留每题请求、提案、核查计划、执行结果与离线证据包。
