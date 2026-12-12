# 建筑仿真的离线依赖

整库重建见[离线操作说明](../../../docs/qualification/offline.md)。本目录保存准备离线包所需的版本、来源和摘要。`wheels/` 与 `native/` 是本机下载目录，由准备者按清单填充。

## 校验依赖

在 Ubuntu 24.04 x86_64 和 Python 3.12 环境中，按 `wheel-index.json` 和 `requirements.lock` 准备 Python 发行包，按 `native-assets.json` 准备 EnergyPlus 26.2.0 与 8.8.0。文件名和目录按 `SHA256SUMS` 放置。

```bash
sha256sum -c SHA256SUMS
python3 -m venv .venv
.venv/bin/python -m pip install --no-index --find-links wheels --require-hashes -r requirements.lock
.venv/bin/python -m pip check
```

## 求解器与材料

| 工作流 | 程序或数据来源 |
| --- | --- |
| 五区建筑年模拟 | `ENERGYPLUS_EXECUTABLE`，默认 `/opt/energyplus26/energyplus`。使用芝加哥 TMY3 气象数据。 |
| BESTEST 600、910 | `ENERGYPLUS_88_EXECUTABLE`，默认 `/opt/energyplus88/energyplus`。使用 Tucson 气象数据。 |
| 热泵与联合闭环 | FMPy 读取 BOPTEST FMU。仿真资源包含匹配的 Fortran 运行库，闭环使用固定策略源码。 |
| 建筑空间与管网 | IfcOpenShell 读取 IFC，WNTR 提供 EPANET 动态库。 |

已发布组件的源码、模型及参考值由[组件库清单](../../../library.json)按摘要登记。[工作流声明](../../../tools/campaign/declaration.py)指定入口和资源的相对位置，执行器在临时目录内还原对应材料。
