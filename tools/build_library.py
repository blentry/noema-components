#!/usr/bin/python3
"""Build a content-pinned library from current component.json declarations."""

from __future__ import annotations

import argparse
import json
from copy import deepcopy
from pathlib import Path

from noema import components
from noema.compiler import compile_component
from noema.model import LIBRARY_FORMAT, canonical, digest

ROOT = Path(__file__).resolve().parents[1]


def declarations(
    authoring, *, include_studies=False, include_semantics=False, include_methods=False
):
    found = {}
    for path in sorted(Path(authoring).glob("*/*/component.json")):
        if path.parent.parent.name == "studies" and not include_studies:
            continue
        if path.parent.parent.name == "semantics" and not include_semantics:
            continue
        if path.parent.parent.name == "methods" and not include_methods:
            continue
        component = components.load(path)
        if component.id in found:
            raise ValueError(f"Repeated authored component {component.id}")
        found[component.id] = (path, component)
    if not found:
        raise ValueError(f"No current component declarations in {authoring}")
    return found


def build(
    destination,
    *,
    authoring=ROOT / "authoring",
    selected=(),
    manifest=None,
    include_studies=False,
    include_semantics=False,
    include_methods=False,
):
    authoring = Path(authoring).resolve()
    destination = Path(destination).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    if (destination / "library.json").exists():
        existing = json.loads((destination / "library.json").read_bytes())
        if existing.get("format") != LIBRARY_FORMAT:
            raise ValueError(
                f"Build destination requires {LIBRARY_FORMAT}"
            )
    authored = declarations(
        authoring,
        include_studies=include_studies,
        include_semantics=include_semantics,
        include_methods=include_methods,
    )
    by_path = {path.resolve(): identity for identity, (path, _) in authored.items()}
    names = {
        component.definition.get("metadata", {}).get("key", identity): identity
        for identity, (_, component) in authored.items()
    }
    roots = [names.get(name, name) for name in selected] if selected else list(authored)
    built, pending, entries = {}, [], []

    def include(identity):
        if identity in built:
            return built[identity]
        if identity in pending:
            raise ValueError(
                "Cyclic authoring dependency " + " -> ".join([*pending, identity])
            )
        if identity not in authored:
            raise ValueError(f"Unknown authored component {identity}")
        path, original = authored[identity]
        pending.append(identity)
        definition = deepcopy(original.definition)
        dependencies = {}
        for alias, reference in definition.get("dependencies", {}).items():
            if isinstance(reference, str):
                target = (path.parent / reference).resolve()
                if target.is_dir():
                    target = target / "component.json"
                if target not in by_path:
                    raise ValueError(
                        f"Unresolved explicit authoring dependency {reference} in {path}"
                    )
                child = include(by_path[target])
            else:
                child = components.resolve(reference, [destination])
            dependencies[alias] = {"id": child.id, "revision": child.revision}
        if "dependencies" in definition:
            definition["dependencies"] = dependencies
        pinned = components.freeze(definition, path.parent)
        compile_component(pinned, [destination])
        components.publish(pinned, destination)
        built[identity] = pinned
        entries.append(
            {
                "id": identity,
                "revision": pinned.revision,
                "version": definition["version"],
                "source": path.relative_to(Path(authoring).resolve()).as_posix(),
                "source_digest": digest(path.read_bytes()),
                "cases": [case["id"] for case in definition.get("cases", [])],
                "assets": pinned.assets,
                "dependencies": dependencies,
            }
        )
        pending.pop()
        return pinned

    for identity in roots:
        include(identity)
    result = {
        "format": "noema.library-build/1",
        "library": str(destination),
        "library_digest": digest((destination / "library.json").read_bytes()),
        "revisions": len(entries),
        "cases": sum(len(entry["cases"]) for entry in entries),
        "components": entries,
    }
    if manifest:
        target = Path(manifest)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(canonical(result))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    parser.add_argument("--authoring", type=Path, default=ROOT / "authoring")
    parser.add_argument("--component", action="append", default=[])
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--include-studies", action="store_true")
    parser.add_argument("--include-semantics", action="store_true")
    parser.add_argument("--include-methods", action="store_true")
    arguments = parser.parse_args()
    result = build(
        arguments.library,
        authoring=arguments.authoring,
        selected=arguments.component,
        manifest=arguments.manifest,
        include_studies=arguments.include_studies,
        include_semantics=arguments.include_semantics,
        include_methods=arguments.include_methods,
    )
    print(
        json.dumps({key: value for key, value in result.items() if key != "components"})
    )


if __name__ == "__main__":
    main()
