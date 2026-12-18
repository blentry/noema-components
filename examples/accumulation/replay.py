"""Run all three paths sequentially, checking every project before handing it off."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from time import perf_counter

from experiment import HERE, ROOT, inventory, require, save


def replay(output, mechanics, library=ROOT):
    output.mkdir(parents=True, exist_ok=False)
    previous = None
    env = {**os.environ, "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
           "PYTHONDONTWRITEBYTECODE": "1"}
    totals = {}
    for stage in "ABC":
        folder = output / stage
        for arm in ("base", "accumulated", "direct"):
            work = folder / arm
            command = [mechanics if arm == "direct" else sys.executable, "-B", HERE / "experiment.py",
                       stage, arm, work, "--library", library, "--mechanics", mechanics]
            if previous:
                command.extend(["--prior", previous])
            start = perf_counter()
            subprocess.run(command, check=True, env=env)
            elapsed = perf_counter() - start
            audit = [sys.executable, "-B", HERE / "reference/audit.py", work / "submissions",
                     "--stage", stage, "--set", "all"]
            reviewed = json.loads(subprocess.check_output(audit, env=env))
            require(reviewed["ok"] and len(reviewed["files"]) == 6, reviewed)
            data = json.loads((work / "summary.json").read_bytes())
            totals[stage, arm] = {"stage": stage, "arm": arm, "wall_s": elapsed,
                                  "new": sum(c["new"] for c in data["cases"]),
                                  "reused": sum(c["reused"] for c in data["cases"]),
                                  "stored_bytes": data["stored_bytes"], "audit": reviewed}
        for submitted in (folder / "base/submissions").glob("*.json"):
            for arm in ("accumulated", "direct"):
                require(submitted.read_bytes() == (folder / arm / "submissions" / submitted.name).read_bytes(),
                        f"Arms differ on {submitted.name}")
        if stage != "C":
            previous = folder / "handoff"
            shutil.copytree(folder / "base/project/files", previous / "files")
            shutil.copytree(folder / "accumulated/bundle", previous / "bundle")
            save(folder / "handoff.json", inventory(previous))
    save(output / "review.json", list(totals.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--mechanics", type=Path, required=True)
    parser.add_argument("--library", type=Path, default=ROOT)
    args = parser.parse_args()
    replay(args.output.absolute(), args.mechanics.absolute(), args.library.resolve())
