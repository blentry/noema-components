"""Deliver a digest-matched, formally verified LUT6 BLIF and its run record."""

from fcntl import LOCK_EX, flock
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from .blif import digest, read


def delivery(data, parameters, *, action_key=None):
    candidate = data["verified"]
    receipt = dict(data["receipt"])
    proof = receipt["verification"]
    destination = data["destination"]
    root = Path(destination["directory"])
    if not root.is_absolute():
        raise ValueError("Delivery directory must be absolute")

    sha256 = digest(candidate)
    if not (receipt["candidate_sha256"] == proof["candidate_sha256"] == sha256
            and receipt["source_sha256"] == proof["source_sha256"]
            and proof["formal_equivalence"] is True
            and proof["named_interface_preserved"] is True
            and proof["syntax_and_structure_valid"] is True):
        raise ValueError("Delivery requires the exact verified BLIF and matching proof")
    mapped = read(candidate, 6)[-1]
    if mapped != proof["candidate_metrics"]:
        raise ValueError("Verified BLIF metrics do not match the delivery bytes")

    network = root / "network.blif"
    notes = root / "README.md"
    record = root / "run.json"
    receipt["delivery"] = {
        "action_key": action_key,
        "path": str(network),
        "sha256": sha256,
        "noema": destination.get("noema", {}),
    }
    raw = proof["source_metrics"]
    baseline = proof["baseline_metrics"]
    versions = receipt["versions"]
    report = f"""# 六输入 LUT 网表

ABC 完成了形式等价证明。对全部二进制输入组合，原电路和 `network.blif` 的 {mapped['outputs']} 个具名输出逐位一致。Yosys 读回并通过结构检查。

| 网表 | 可达表数 | 最大逻辑深度 |
| --- | ---: | ---: |
| 原始 BLIF | {raw['lut_count']} | {raw['lut_depth']} |
| 本机 ABC 直接映射 | {baseline['lut_count']} | {baseline['lut_depth']} |
| 交付 BLIF | {mapped['lut_count']} | {mapped['lut_depth']} |

每张表最多接 {mapped['max_fanin']} 个信号。表数包含 {mapped['constant_drivers']} 张可达常量表，不可达表有 {mapped['dead_tables']} 张。输入和常量的深度记为 0。

## 离线复做

在新工程中通过 Noema MCP 导入组件包。用 `blob` 固定源 BLIF，发布目标并调用 `propose` 和 `check-plan`。运行选定的计划，提供 BLIF、映射选项和绝对输出路径。此次映射选项为 `{receipt.get('profile', 'unsigned adder recipe')}`。

[run.json](run.json) 记录实际运行的命令、工具版本、证明输出、源文件与交付摘要和执行信息。交付 SHA‑256 为 `{sha256}`。

- Noema {versions['noema']}
- Python {versions['python']}
- {versions['yosys']}
- {versions['abc'].splitlines()[-1]}
"""
    root.mkdir(parents=True, exist_ok=True)
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try:
        flock(fd, LOCK_EX)
        with TemporaryDirectory(prefix=".noema-lut6-", dir=root) as directory:
            staging = Path(directory)
            (staging / network.name).write_bytes(candidate)
            (staging / notes.name).write_text(report, encoding="utf-8")
            (staging / record.name).write_text(
                json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            for target in (notes, record, network):
                (staging / target.name).replace(target)
    finally:
        os.close(fd)
    return {"delivery": {
        "network": str(network),
        "readme": str(notes),
        "run_record": str(record),
        "sha256": sha256,
        "metrics": mapped,
        "equivalent": True,
    }}
