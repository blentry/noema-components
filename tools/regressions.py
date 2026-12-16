#!/usr/bin/python3
"""Run scientific source tests using each declaration's recorded runtime."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]


def regressions(
    runtime,
    destination,
    authoring=ROOT / "authoring",
    core_python=None,
    noema_source=None,
):
    runtime, destination = Path(runtime).resolve(), Path(destination).resolve()
    noema_source = Path(noema_source).resolve() if noema_source else None
    if noema_source is not None and not (noema_source / "noema" / "__init__.py").is_file():
        raise ValueError(f"No Noema source package under {noema_source}")
    destination.mkdir(parents=True, exist_ok=True)
    outcomes = []
    with TemporaryDirectory(prefix="noema-source-regressions-") as temporary:
        source = Path(temporary) / "authoring"
        shutil.copytree(authoring, source)
        for file in sorted(source.rglob("test_*.py")):
            folder = file.parent
            while not (folder / "component.json").is_file() and folder != source:
                folder = folder.parent
            if folder == source:
                # Reference materials and cross-component suites have no owner.
                folder, definition = file.parent, {}
            else:
                definition = json.loads((folder / "component.json").read_bytes())
            declared = definition.get("metadata", {}).get("regression", {})
            declared_environment = declared.get("env", {})
            profile = declared.get("profile", "core")
            python = Path(core_python).absolute() if profile == "core" and core_python else runtime / "env" / profile / "bin/python"
            if not python.is_file():
                raise ValueError(f"Missing declared test interpreter: {python}")
            pythonpath = [str(folder)]
            if noema_source is not None:
                pythonpath.insert(0, str(noema_source))
            if declared_environment.get("PYTHONPATH"):
                pythonpath.append(declared_environment["PYTHONPATH"])
            environment = {**os.environ, **declared_environment, "PYTHONPATH": os.pathsep.join(pythonpath),
                           "PYTHONDONTWRITEBYTECODE": "1"}
            relative = file.relative_to(source).as_posix()
            log = destination / (relative.replace("/", "_") + ".log")
            with log.open("w") as stream:
                result = subprocess.run([str(python), "-B", "-m", "unittest", "discover", "-s", str(file.parent),
                    "-p", file.name, "-v"], cwd=folder, env=environment, stdout=stream,
                    stderr=subprocess.STDOUT, timeout=1200, check=False)
            text = log.read_text()
            count = re.search(r"^Ran ([1-9]\d*) tests? in ", text, re.MULTILINE)
            outcome = {"source": relative, "profile": profile, "returncode": result.returncode,
                       "count": int(count[1]) if count else 0, "log": str(log),
                       "passed": result.returncode == 0 and count is not None and "skipped=" not in text}
            outcomes.append(outcome)
            print(json.dumps(outcome), flush=True)
    report = {"passed": bool(outcomes) and all(item["passed"] for item in outcomes),
              "suites": len(outcomes), "tests": sum(item["count"] for item in outcomes), "outcomes": outcomes}
    (destination / "report.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runtime", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--core-python", type=Path)
    parser.add_argument("--noema-source", type=Path)
    args = parser.parse_args()
    report = regressions(args.runtime, args.destination, core_python=args.core_python,
                         noema_source=args.noema_source)
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
