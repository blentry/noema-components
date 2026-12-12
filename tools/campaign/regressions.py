"""Run component tests in writable copies using the kit's locked interpreters."""

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from catalog import AUTHORING, GRID, load


def main():
    runtime = Path(os.environ["NOEMA_RUNTIME"])
    logs = runtime / "regressions"
    logs.mkdir(exist_ok=True)
    studies = load()
    total = 0
    with tempfile.TemporaryDirectory(dir=runtime) as temporary:
        base = Path(temporary) / "authoring"
        shutil.copytree(AUTHORING, base)
        suites = sorted(base.rglob("test_*.py"))
        for file in suites:
            folder = file.parent.parent if file.parent.name == "tests" else file.parent
            name = folder.name
            profile = "grid" if name == GRID else studies[name].profile or "core"
            python = runtime / "env" / profile / "bin/python"
            log = logs / f"{name}-{file.stem}.log"
            env = dict(
                os.environ,
                PYTHONPATH=str(folder),
                ENERGYPLUS_EXECUTABLE="/opt/energyplus26/energyplus",
                ENERGYPLUS_88_EXECUTABLE="/opt/energyplus88/energyplus",
                FREEROUTING_CLI="/usr/bin/freerouting-cli",
            )
            with log.open("w") as stream:
                result = subprocess.run(
                    [
                        python,
                        "-m",
                        "unittest",
                        "discover",
                        "-s",
                        file.parent,
                        "-p",
                        file.name,
                        "-v",
                    ],
                    cwd=folder,
                    env=env,
                    stdout=stream,
                    stderr=subprocess.STDOUT,
                )
            text = log.read_text()
            count = re.search(r"^Ran ([1-9]\d*) tests? in ", text, re.M)
            if result.returncode or not count or "skipped=" in text:
                raise RuntimeError(f"Check {log}: {text[-1200:]}")
            total += int(count[1])
    if not total:
        raise RuntimeError("Missing component tests")
    print(f"Passed {total} component tests in {len(suites)} suites", flush=True)


if __name__ == "__main__":
    main()
