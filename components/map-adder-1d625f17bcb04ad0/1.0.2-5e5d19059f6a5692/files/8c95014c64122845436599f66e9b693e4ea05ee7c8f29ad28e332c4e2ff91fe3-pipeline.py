"""Offline LUT6 generation, formal checking, and delivery as reusable Noema steps."""

from datetime import datetime, timezone
from importlib import metadata
import json
from pathlib import Path
from subprocess import run as subprocess_run
from tempfile import TemporaryDirectory
import platform

from .adder import network
from .blif import abc, digest, read


def mapping(data, parameters, *, action_key=None):
    source = data["source"]
    recipe = data["recipe"]
    model, inputs, outputs, source_metrics = read(source)
    a, b = recipe["operands"]
    sums, carry_out = recipe["sums"], recipe["carry_out"]
    width = len(a)
    if not width or len(b) != width or len(sums) != width:
        raise ValueError("operand and sum widths must agree")
    if set(a + b) != set(inputs) or len(a + b) != len(inputs):
        raise ValueError("operand names must partition the source primary inputs")
    if set(sums + [carry_out]) != set(outputs) or len(sums) + 1 != len(outputs):
        raise ValueError("sum and carry names must cover the source primary outputs")
    blocks = recipe["blocks"]
    split = recipe["split"]
    if any(type(size) is not int or size < 1 for size in blocks) or sum(blocks) != width:
        raise ValueError("positive block lengths must sum to operand width")
    if type(split) is not int or split < 3:
        raise ValueError("carry decomposition split must be at least three")
    started = datetime.now(timezone.utc).isoformat()
    generated = network(model, inputs, outputs, [a, b], sums, carry_out, blocks, split)
    with TemporaryDirectory(prefix="lut6-map-") as directory:
        root = Path(directory)
        (root / "generated.blif").write_bytes(generated)
        commands = "read_blif generated.blif; mfs2; lutpack; write_blif candidate.blif; print_stats"
        log = abc(directory, commands)
        # ABC emits a wall-clock comment. Omit comments for reproducible bytes.
        lines = (root / "candidate.blif").read_text(encoding="ascii").splitlines()
        candidate = ("\n".join(line for line in lines if not line.startswith("#")) + "\n").encode("ascii")
    metrics = read(candidate, 6)[-1]
    versions = {
        "python": platform.python_version(),
        "noema": metadata.version("noema"),
        "yosys": subprocess_run(["yosys", "-V"], capture_output=True, text=True, check=True, timeout=120).stdout.strip(),
        "abc": abc(".", "version").strip(),
    }
    receipt = {
        "started_utc": started,
        "finished_utc": datetime.now(timezone.utc).isoformat(),
        "action_key": action_key,
        "source_sha256": digest(source),
        "candidate_sha256": digest(candidate),
        "recipe": recipe,
        "versions": versions,
        "source_metrics": source_metrics,
        "generated_metrics": read(generated, 6)[-1],
        "mapped_metrics": metrics,
        "mapping": {"argv": ["yosys-abc", "-c", commands], "log": log},
    }
    return {"candidate": candidate, "mapping_receipt": receipt}


def verification(data, parameters, *, action_key=None):
    source, candidate = data["source"], data["candidate"]
    receipt = dict(data["mapping_receipt"])
    _, inputs, outputs, source_metrics = read(source)
    _, candidate_inputs, candidate_outputs, metrics = read(candidate, 6)
    if set(inputs) != set(candidate_inputs) or set(outputs) != set(candidate_outputs):
        raise ValueError("candidate changed the named primary interface")
    with TemporaryDirectory(prefix="lut6-verify-") as directory:
        root = Path(directory)
        (root / "source.blif").write_bytes(source)
        (root / "candidate.blif").write_bytes(candidate)
        proof_command = "cec -T 120 source.blif candidate.blif"
        proof_log = abc(directory, proof_command, timeout=130)
        if "Networks are equivalent." not in proof_log:
            raise ValueError("ABC did not complete a successful equivalence proof")
        baseline_command = "read_blif source.blif; strash; if -K 6; write_blif baseline.blif; print_stats"
        baseline_log = abc(directory, baseline_command)
        baseline_metrics = read((root / "baseline.blif").read_bytes(), 6)[-1]
        yosys_script = "read_blif candidate.blif; hierarchy -check; check -assert; stat"
        result = subprocess_run(
            ["yosys", "-Q", "-T", "-p", yosys_script], cwd=directory,
            capture_output=True, text=True, check=True, timeout=120,
        )
    receipt["verification"] = {
        "action_key": action_key,
        "source_sha256": digest(source),
        "candidate_sha256": digest(candidate),
        "named_interface_preserved": True,
        "formal_equivalence": True,
        "formal_method": "ABC combinational equivalence, primary ports paired by name, all binary input combinations",
        "proof_argv": ["yosys-abc", "-c", proof_command],
        "proof_log": proof_log,
        "readback_argv": ["yosys", "-Q", "-T", "-p", yosys_script],
        "readback_log": result.stdout + result.stderr,
        "syntax_and_structure_valid": True,
        "candidate_metrics": metrics,
        "baseline_metrics": baseline_metrics,
        "baseline_argv": ["yosys-abc", "-c", baseline_command],
        "baseline_log": baseline_log,
        "source_metrics": source_metrics,
        "completed_utc": datetime.now(timezone.utc).isoformat(),
    }
    return {"verified": candidate, "receipt": receipt}


def check(data, parameters):
    source, candidate = data["source"], data["verified"]
    receipt = data["receipt"]
    evidence = receipt["verification"]
    return (
        digest(source) == evidence["source_sha256"] == receipt["source_sha256"]
        and digest(candidate) == evidence["candidate_sha256"] == receipt["candidate_sha256"]
        and evidence["formal_equivalence"] is True
        and evidence["named_interface_preserved"] is True
        and evidence["syntax_and_structure_valid"] is True
        and read(candidate, 6)[-1] == evidence["candidate_metrics"]
    )


def delivery(data, parameters, *, action_key=None):
    candidate = data["verified"]
    receipt = dict(data["receipt"])
    destination = data["destination"]
    root = Path(destination["directory"])
    if not root.is_absolute():
        raise ValueError("delivery directory must be absolute")
    if digest(candidate) != receipt["verification"]["candidate_sha256"]:
        raise ValueError("verified bytes changed before delivery")
    root.mkdir(parents=True, exist_ok=True)
    target = root / "network.blif"
    temporary = root / "network.blif.tmp"
    temporary.write_bytes(candidate)
    temporary.replace(target)
    receipt["delivery"] = {
        "action_key": action_key, "sha256": digest(target.read_bytes()),
        "path": str(target), "noema": destination["noema"],
        "completed_utc": datetime.now(timezone.utc).isoformat(),
    }
    proof = receipt["verification"]
    mapped = proof["candidate_metrics"]
    raw = proof["source_metrics"]
    baseline = proof["baseline_metrics"]
    versions = receipt["versions"]
    report = f"""# 六输入 LUT 加法器

交付文件为 `network.blif`。ABC 已完成全部二进制输入上的等价证明，全部 {mapped['outputs']} 个具名输出包含最高位进位，Yosys 已成功读回并通过结构检查。

| 电路 | 可达 LUT 表数 | 最长 LUT 层数 |
| --- | ---: | ---: |
| 原始 BLIF | {raw['lut_count']} | {raw['lut_depth']} |
| 本机 ABC 直接 LUT6 映射 | {baseline['lut_count']} | {baseline['lut_depth']} |
| 交付网表 | {mapped['lut_count']} | {mapped['lut_depth']} |

相对原始 BLIF，表数减少 {(1-mapped['lut_count']/raw['lut_count'])*100:.2f}%，层数减少 {(1-mapped['lut_depth']/raw['lut_depth'])*100:.2f}%。相对本机 ABC 直接映射，表数减少 {(1-mapped['lut_count']/baseline['lut_count'])*100:.2f}%，层数减少 {(1-mapped['lut_depth']/baseline['lut_depth'])*100:.2f}%。

面积以输出可达的 `.names` 数量衡量，深度以最长路径上的非零输入表数衡量。输入和常量的深度为零。交付网表最大输入数为 {mapped['max_fanin']}，常量表为 {mapped['constant_drivers']}，无效表为 {mapped['dead_tables']}。这些指标描述逻辑网表，物理布局布线后的面积与时间尚待测量。

## 构造和选择

将低位到高位分成 {receipt['recipe']['blocks']} 位的组。组内每个 LUT 最多接收两对输入位和一个进位。组边界并行计算“本组会产生进位”和“本组会传递进位”，再合成实际进位。使用 ABC 的 `mfs2; lutpack` 整理网表。

选择规则由本次实现确定，保留相对直接映射在表数和层数上均改善的一版。搜索记录见工程的 `.noema/tasks/adder-six-input-lut-mapping.md`。此交付提供该版本的实测结果，最优性尚未证明。

## 离线复做

在工程根目录运行下面的命令，需本机已有相同工具。

```sh
python3 .noema/adder-lut/reproduce.py
```

脚本调用和 Noema 相同的固定组件实现，重新生成网表、证明等价并写出交付文件。脚本路径和参数保存在工程内，输入摘要固定为 `{receipt['source_sha256']}`。可复用组件与本次执行证据保存在 `.noema/adder-lut-bundle`，可用 Noema 的 `import-bundle` 导入其他本机工程。

实际运行的命令、完整输出、时间、摘要和 Noema 标识见 `run.json`。直接映射基线采用 `read_blif source.blif; strash; if -K 6`。等价检查采用 `cec -T 120 source.blif candidate.blif`，按端口名匹配。Yosys 采用 `read_blif candidate.blif; hierarchy -check; check -assert; stat`。

## 工具和实际执行

- Python {versions['python']}
- Noema {versions['noema']}
- {versions['yosys']}
- {versions['abc'].splitlines()[-1]}
- 开始时间为 {receipt['started_utc']}
- Noema 计划为 `{destination['noema']['plan']}`
- Noema 执行为 `{destination['noema']['execution']}`
- 交付 SHA-256 为 `{digest(candidate)}`

输入要求来自 `input/README.md` 和 `input/GRADING.md`。本次仅使用本机资料和工具，运行离线。比较基线采用本机实跑结果。
"""
    (root / "run.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (root / "README.md").write_text(report, encoding="utf-8")
    return {"delivery": {
        "network": str(target), "readme": str(root / "README.md"),
        "run_record": str(root / "run.json"), "sha256": digest(candidate),
        "metrics": mapped, "equivalent": True,
    }}
