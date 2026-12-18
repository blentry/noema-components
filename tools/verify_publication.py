#!/usr/bin/python3
"""Independently reload and compile every current published revision."""

import argparse
import json
from pathlib import Path

from noema import components
from noema.compiler import compile_component
from noema.model import digest


def verify(library):
    library = Path(library).resolve()
    entries, offset = [], 0
    while True:
        page = components.discover([library], offset=offset, limit=100)
        entries.extend(page["items"])
        if page["next_offset"] is None:
            break
        offset = page["next_offset"]
    records = []
    for entry in entries:
        reference = {"id": entry["id"], "revision": entry["revision"]}
        component = components.resolve(reference, [library])
        program = compile_component(component, [library])
        records.append(
            {
                **reference,
                "cases": [case["id"] for case in component.definition.get("cases", [])],
                "assets": len(component.assets),
                "fingerprint": program.fingerprint,
            }
        )
    return {
        "format": "noema.library-verification/1",
        "passed": True,
        "library_digest": digest((library / "library.json").read_bytes()),
        "revisions": len(records),
        "cases": sum(len(record["cases"]) for record in records),
        "components": records,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.library), sort_keys=True))
