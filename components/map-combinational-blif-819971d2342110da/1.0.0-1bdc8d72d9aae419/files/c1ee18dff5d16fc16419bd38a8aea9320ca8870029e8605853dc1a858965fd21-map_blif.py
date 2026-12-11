"""Map an acyclic, single-model combinational BLIF with installed ABC."""

from datetime import datetime, timezone
from importlib.metadata import version
import os
from pathlib import Path
import platform
from subprocess import run
from tempfile import TemporaryDirectory

from .blif import ABC, digest, read


FLOWS = {
    "packed": "strash; dc2; dch; if -K 6; mfs2; lutpack",
    "direct": "strash; if -K 6",
}


def mapping(data, parameters, *, action_key=None):
    source = data["source"]
    options = data["options"]
    if not isinstance(options, dict) or options.keys() - {"profile"}:
        raise ValueError("Mapping options accept only the profile field")
    profile = options.get("profile", "packed")
    if not isinstance(profile, str) or profile not in FLOWS:
        raise ValueError("Mapping profile must be packed or direct")
    _, inputs, outputs, source_metrics = read(source)
    started = datetime.now(timezone.utc).isoformat()
    script = f"read_blif source.blif; {FLOWS[profile]}; write_blif candidate.blif; print_stats"
    argv = [ABC, "-s", "-c", script]
    env = {**os.environ, "LC_ALL": "C"}
    with TemporaryDirectory(prefix="noema-map-blif-") as directory:
        root = Path(directory)
        (root / "source.blif").write_bytes(source)
        result = run(argv, cwd=root, env=env, text=True, capture_output=True,
                     check=True, timeout=120)
        log = result.stdout + result.stderr
        target = root / "candidate.blif"
        if not target.is_file():
            raise ValueError(f"ABC did not write the candidate BLIF.\n{log}")
        candidate = target.read_bytes()

    first, _, remaining = candidate.partition(b"\n")
    if first.startswith(b'# Benchmark "') and b'" written by ABC on ' in first:
        candidate = remaining
    _, mapped_inputs, mapped_outputs, metrics = read(candidate, 6)
    if set(mapped_inputs) != set(inputs) or set(mapped_outputs) != set(outputs):
        raise ValueError("ABC changed the named primary interface")
    abc_version = run([ABC, "-s", "-c", "version"], env=env, text=True,
                      capture_output=True, check=True, timeout=10).stdout.strip()
    yosys_version = run(["yosys", "-V"], env=env, text=True,
                        capture_output=True, check=True, timeout=10).stdout.strip()
    return {
        "candidate": candidate,
        "mapping_receipt": {
            "profile": profile,
            "action_key": action_key,
            "started_utc": started,
            "finished_utc": datetime.now(timezone.utc).isoformat(),
            "source_sha256": digest(source),
            "candidate_sha256": digest(candidate),
            "source_metrics": source_metrics,
            "mapped_metrics": metrics,
            "mapping": {"argv": argv, "log": log},
            "versions": {
                "noema": version("noema"),
                "python": platform.python_version(),
                "yosys": yosys_version,
                "abc": abc_version,
            },
        },
    }
