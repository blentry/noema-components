# 数字组件本地资格运行报告

2026 年 12 月 12 日，在 Ubuntu 24.04 x86_64 和 CPython 3.12.3 上复测。固定案例通过 MCP 执行和评估，单元测试由[回归入口](../../tools/campaign/regressions.py)在可写副本上运行。各项对照见[资格依据](../../docs/qualification/basis.md)。

## 运行结果

| 组件目录 | 独立用例 | 单元测试 | 结果 |
|---|---:|---:|---|
| `digit-centroid-model` | 1 | 2 | 通过。固定 3823 行训练、1797 行测试，正确 1606，准确率 0.8937117418，输出模型 SHA-256 `45e74d4ef8ecf5f402fc7f62d2241e628441914b9e060e9d5c302304ac923aea`。 |
| `roman-wheel` | 2 | 2 | 通过。构建并由 pip 离线安装两个 wheel，分别核验 27 个 Exercism 规范案例和版本 2 解码往返。 |
| `survey-data-product` | 2 | 2 | 通过。生成 32768 字节 SQLite 文件，SQLite integrity_check 为 `ok`，无外键错误，两份 SQL 报告与 CSV 独立统计一致。 |
| `roman-local-service` | 1 | 6 | 通过。本机 loopback HTTP 服务实测版本 `1.0.0 → 2.0.0 → 1.0.0`，升级后解码可用，恢复后新增解码路由返回 404。 |

总计 6 条案例、12 项单元测试通过。服务测试覆盖升级、恢复、错误探针、缺失或损坏的构建产物，以及交换两个版本时的拒绝行为。

## 固定材料摘要

- UCI `optdigits.tra`：`e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd`
- UCI `optdigits.tes`：`6ebb3d2fee246a4e993632ddf8a00a3c41bee6014c373ed9d9216ba7f651b8`
- 已拟合数字模型：`45e74d4ef8ecf5f402fc7f62d2241e628441914b9e060e9d5c302304ac923aea`
- Exercism canonical data：`27861b656f2add62bc13300a8e21dd82d27f176382f1acc86079ec2321f83c7f`
- Survey CSV：摘要分别列于 `survey-data-product/run.py` 和 `survey-data-product/README.md`
- SQLite 产品：`52764c2db95c0de5ba1e4ffcf12ae1db5f430c88cf2644854ae76f759939472b`
- v1 wheel：`68e285d9668bb2914c5b062cdcebfde52d88d5fec0f2034bcd1f7d64f403c0fb`
- v2 wheel：`00b3030dc23d8042bc0731daabf80f9eed9ce0cebd8b6ac2afb0de25c0ef9589`

数据和模型组件的精确适用边界、来源、许可、参考推导和重放方式见各目录 README。UCI 结果是最近类中心基线，低于数据说明中 k-NN 基准所列准确率。Survey 是教学快照。wheel 与 SQLite 的二进制摘要受当前构建输入和环境约束，已在各自实现中做摘要检查。
