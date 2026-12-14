# 跨价格复用同一份证书

`request` 是非负闭区间 `{"lower":2,"upper":5}`，两端相同即点价。`facts`、`schedule` 与 `certificate` 分别为两日事实、受测方案和[换水证书](../water-exchange-certificate/)。核查先运行证书组件导出的同一份独立检查器，拒绝旧事实、已改变的首日行动和被篡改的阈值。

令 `I` 为给定区间、`P` 为该方案最优的价格集合。`all_prices` 在 `I` 包含于 `P` 时为 `pass`，否则为 `fail`。`optimal` 在二者无交集时为 `fail`，完全包含时为 `pass`，其余情形为 `unknown`，并询问 `SecondDayWaterTariff`。一个严格更便宜的端点方案只反驳全称，不代表实际价格恰是该端点。非负单价且供应足额的边界见[组合说明](../water-horizon-model/)。

`cost` 单独核对方案声明的账单。若改变单价会改变该方案费用，账单只在区间内某个价格成立时，成本一致性也保留未知。结果中的 `counterexample` 或 `tie` 是具体的端点见证；没有给出并列见证并不证明唯一性。`check.py` 按端点与边际节省额改变的折点独立复核，包含「区间内部只有单点成立」的回归。
