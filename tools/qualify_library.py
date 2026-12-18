#!/usr/bin/python3
"""Run each declared scientific case through the current public qualification API."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from noema import api, components
from noema.model import canonical, digest


def configure_runtimes(project, runtime_root, *, runtimes=None):
    configured = {}
    if runtime_root is not None:
        for executable in sorted(
            (Path(runtime_root).resolve() / "env").glob("*/bin/python")
        ):
            configured[executable.parent.parent.name] = str(executable)
        if not configured:
            raise ValueError(f"No declared interpreters under {runtime_root}/env")
    configured.update({name: str(Path(path).absolute()) for name, path in (runtimes or {}).items()})
    for profile, executable in configured.items():
        api.operate(
            str(project),
            operation="configure_runtime",
            arguments={
                "profile": profile,
                "python": executable,
            },
        )
    return configured


def qualify(project, library, *, selected=(), runtime_root=None, runtimes=None, report=None):
    project, library = Path(project).resolve(), Path(library).resolve()
    project.mkdir(parents=True, exist_ok=True)
    api.open_project(str(project), libraries=[str(library)])
    configured = configure_runtimes(project, runtime_root, runtimes=runtimes)
    entries, offset = [], 0
    while True:
        page = components.discover([library], offset=offset, limit=100)
        entries.extend(page["items"])
        if page["next_offset"] is None:
            break
        offset = page["next_offset"]
    results = []
    matched = set()
    for entry in entries:
        reference = {"id": entry["id"], "revision": entry["revision"]}
        component = components.resolve(reference, [library])
        if (
            not component.definition.get("cases")
            and component.definition.get("metadata", {}).get("group") == "studies"
        ):
            continue
        key = component.definition.get("metadata", {}).get("key", component.id)
        names = {key, component.id}
        if selected and not names.intersection(selected):
            continue
        matched.update(names.intersection(selected))
        try:
            result = api.operate(
                str(project),
                operation="qualify",
                arguments={
                    "component": reference,
                    "libraries": [str(library)],
                },
            )
            for case in result["cases"]:
                if case["status"] != "completed":
                    continue
                review = api.operate(str(project), operation="recheck", arguments={"run": case["run"]})
                case["integrity"] = review["integrity"]
                case["passed"] = (case["passed"] and review["integrity"]["ok"]
                                  and not review["changes"] and not review["reexecuted"])
            result["passed"] = result["passed"] and all(case["passed"] for case in result["cases"])
        except (ValueError, RuntimeError, OSError, KeyError, TypeError) as error:
            result = {
                "component": component.id,
                "revision": component.revision,
                "passed": False,
                "cases": [],
                "error": {"type": type(error).__name__, "message": str(error)},
            }
        results.append({"key": key, **result})
        print(
            json.dumps(
                {
                    "key": key,
                    "passed": result["passed"],
                    "cases": len(result.get("cases", [])),
                    **({"error": result["error"]} if "error" in result else {}),
                }
            ),
            flush=True,
        )
    unknown = set(selected) - matched
    if unknown:
        raise ValueError(f"Unknown component selections {sorted(unknown)}")
    result = {
        "format": "noema.library-qualification/1",
        "library": str(library),
        "library_digest": digest((library / "library.json").read_bytes()),
        "project": str(project),
        "runtimes": configured,
        "revisions": len(results),
        "cases": sum(len(item.get("cases", [])) for item in results),
        "passed": bool(results) and all(item["passed"] for item in results),
        "components": results,
    }
    target = Path(report) if report else project / "qualification.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(canonical(result))
    return result


def runtime_argument(value):
    profile, separator, executable = value.partition("=")
    if not separator or not profile.strip() or not executable.strip():
        raise argparse.ArgumentTypeError("Use NAME=PYTHON for a runtime profile")
    return profile, executable


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("library", type=Path)
    parser.add_argument("--component", action="append", default=[])
    parser.add_argument("--runtime-root", type=Path)
    parser.add_argument("--runtime", type=runtime_argument, action="append", default=[])
    parser.add_argument("--report", type=Path)
    arguments = parser.parse_args()
    result = qualify(
        arguments.project,
        arguments.library,
        selected=arguments.component,
        runtime_root=arguments.runtime_root,
        runtimes=dict(arguments.runtime),
        report=arguments.report,
    )
    print(
        json.dumps({key: value for key, value in result.items() if key != "components"})
    )
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
