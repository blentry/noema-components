#!/usr/bin/python3
"""Seal a verified current library into an empty, byte-audited offline directory."""

import argparse
import json
import shutil
from pathlib import Path

from noema.model import canonical, digest
from verify_publication import verify


def seal(library, destination):
    library, destination = Path(library).resolve(), Path(destination).resolve()
    verification = verify(library)
    if destination.exists() and any(destination.iterdir()):
        raise ValueError("Seal destination must be empty")
    destination.mkdir(parents=True, exist_ok=True)
    published = json.loads((library / "library.json").read_bytes())
    selected = {"library.json"}
    for entry in published["entries"]:
        component = Path(entry["path"])
        selected.add(component.as_posix())
        selected.update(
            (component.parent / asset).as_posix() for asset in entry["assets"]
        )
    for relative in sorted(selected):
        target = destination / "library" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(library / relative, target)
    files = {
        path.relative_to(destination).as_posix(): digest(path.read_bytes())
        for path in sorted(destination.rglob("*"))
        if path.is_file()
    }
    manifest = {
        "format": "noema.library-seal/1",
        "verification": verification,
        "files": files,
    }
    (destination / "inventory.json").write_bytes(canonical(manifest))
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    value = seal(args.library, args.destination)
    print(json.dumps({"files": len(value["files"]), "passed": True}))
