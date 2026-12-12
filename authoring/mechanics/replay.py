"""Replay component cases through Noema's isolated Python import layout."""

from __future__ import annotations

import importlib
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from types import ModuleType
from uuid import uuid4


ROOT = Path(__file__).resolve().parent


def call_isolated(component: Path, source_name: str, function_name: str, data: dict, parameters: dict):
    """Mirror Noema's private package, __entry__.py, and material resource layout."""
    package_name = "_noema_test_" + uuid4().hex
    with TemporaryDirectory(prefix="mechanics-component-test-") as temporary:
        directory = Path(temporary)
        shutil.copyfile(component / source_name, directory / "__entry__.py")
        resources = component / "resources"
        if resources.is_dir():
            for path in resources.rglob("*"):
                if path.is_file():
                    target = directory / path.relative_to(component)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(path, target)

        package = ModuleType(package_name)
        package.__path__ = [str(directory)]
        sys.modules[package_name] = package
        try:
            entry = importlib.import_module(package_name + ".__entry__")
            function = getattr(entry, function_name)
            return function(data, parameters)
        finally:
            for name in list(sys.modules):
                if name == package_name or name.startswith(package_name + "."):
                    sys.modules.pop(name, None)


def replay(component: Path) -> list[tuple[dict, dict]]:
    cases = json.loads((component / "cases.json").read_text(encoding="utf-8"))
    verified = []
    for case in cases:
        request_data = {"request": case["request"]}
        run_output = call_isolated(component, "run.py", "run", request_data, {})
        outputs = {**request_data, **run_output}
        json.dumps(outputs, allow_nan=False)
        if not call_isolated(component, "check.py", "check", outputs, {}):
            raise AssertionError(f"{case['id']} failed check.py")

        oracle_parameters = {
            "reference": case["expected"],
            "inputs": request_data,
            "scope": {
                "slab-heat-conduction-fe": "NAFEMS T3",
                "turek-horn-fsi1": "Turek–Hron FSI1 steady benchmark",
            }.get(component.name, component.name),
            **{key: case[key] for key in ("atol", "rtol") if key in case},
        }
        oracle_result = call_isolated(
            component,
            "oracle.py",
            "check",
            outputs,
            oracle_parameters,
        )
        if not oracle_result:
            raise AssertionError(f"{case['id']} failed oracle.py")
        print(component.name, case["id"], "check=PASS", "oracle=PASS", flush=True)
        verified.append((case, outputs))
    return verified


if __name__ == "__main__":
    selected = sys.argv[1:] or [
        path.name for path in sorted(ROOT.iterdir())
        if path.is_dir() and (path / "cases.json").is_file()
    ]
    for slug in selected:
        for case, output in replay(ROOT / slug):
            result = output["result"]
            print(
                {
                    key: result[key]
                    for key in case["expected"]
                    if key in result and not isinstance(result[key], list)
                },
                flush=True,
            )
