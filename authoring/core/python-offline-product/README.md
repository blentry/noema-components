# 纯 Python 离线程序

构建组件接收源码树 `source` 和构建请求 `request`。它不认识汽车、列车或热泵。只要源码树满足 [两个固定示例](cases.json) 的格式，就能把 UTF-8 源文件、资源和许可原样放入单个 `.pyz`。入口为 `__main__.py`，标准输入和输出各为一个 JSON 值，环境是本机 CPython 3.12.3 和标准库。构建器会实际执行传入程序，请只使用已知来源的本机材料。

`request.filename` 是不带目录的 `.pyz` 文件名，`request.probe` 是一次试运行输入。`report.value.archive_base64` 为归档字节的 Base64，`digest` 是归档摘要；`manifest` 给出来源、所需环境、入口、许可及成员摘要，`observed` 是独立进程的输出。检查器核对每份原件并重新执行。两个资格案例只说明打包和资源读取，不证明某个物理模型正确。

## 产品验收

从组件仓根目录运行。`NOEMA_RUNTIME` 指向已准备好 `env/building/bin/python` 的离线运行目录。下面会在新工程内登记用到的草稿，不写共享库；已有同版暂存库时可加 `--library /绝对路径/暂存库`，从库读取。

```sh
work=$(mktemp -d)
../noema/.venv/bin/python -B tools/accept_products.py "$work"
```

[验收脚本](../../../tools/accept_products.py) 用公开 MCP 接口从已知质量和构建请求求出两步路线：[纵向模型](../../transport/longitudinal-balance/README.md)交付源码树，本组件构建 `wheel.pyz`。关闭 MCP 后，只带成品进入空目录，换一个输入反求加速度。同批还检查变质量拒绝和[热泵策略替换](../../building/boptest-building-energy-closed-loop/README.md)。`acceptance.json` 分别记录选路、执行、判断、程序摘要与独立运行结果；交付清单在 `solver/manifest.json` 和 `loop/manifest.json`。文件在交付清单里，不代表它已经运行。

在任意目录可单独运行成品：

```sh
/usr/bin/python3 -I -S -B "$work/wheel.pyz" <<'JSON'
{"wheel_force_N":-1050,"resistance_N":50,"projection":0,"distance_m":5}
JSON
```

此样板在构建时已经绑定实际质量 1000 kg 和旋转等效质量 100 kg。输入制动力 -1050 N、阻力 50 N，惯性质量 1100 kg，因此加速度 -1 m/s²，5 m 内的轮周功 -5250 J，正功 0 J。改为给出 `acceleration_mps2` 可反求轮周力；不能同时给两者。要换质量须重新生成模型和构建程序。
