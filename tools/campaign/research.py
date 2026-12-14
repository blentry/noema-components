"""Assemble the blind-study libraries from admitted, independently frozen revisions."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from catalog import COHORTS, digest, unique, write
from noema import graph_workspace as ws
from noema.file_library import FileLibrary
from noema.knowledge import n
from qualify import require


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def inspect(root, frozen, level):
    library = FileLibrary(root)
    ids = {record["revision"] for record in frozen.values()}
    require(ids == library.entries.keys() and len(ids) == len(frozen), root)
    library.check_execution(ids)
    files = {"library.json"}
    future = [key.encode() for group in COHORTS[level:] for key in group]
    for iri, entry in library.entries.items():
        rows = ws.jsonld(read(root / entry["path"]))
        require({q.graph_name.value for q in rows} == {iri}, iri)
        require(ws.fingerprint(rows) == entry["digest"], iri)
        require({q.object.value for q in rows if q.predicate == n("usesGraph")} <= ids, iri)
        require({c["graph"] for c in entry["admission"]["reuse_candidates"]} <= ids, iri)
        files.add(entry["path"])
        files.update(item["path"] for item in entry["materials"])
    actual = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
    require(files == actual, sorted(actual ^ files))
    for filename in files:
        path = root / filename
        data = path.read_bytes()
        require(not path.is_symlink() and not any(key in data for key in future), path)
    library.check_snapshot()
    return library


def merge(previous, incoming, target):
    require(previous.entries.keys() & incoming.entries.keys(), "No shared runner")
    entries, files = {}, {}
    for source in (previous, incoming):
        for graph, entry in source.entries.items():
            require(entries.setdefault(graph, entry) == entry, f"Changed admission {graph}")
            for name in [entry["path"], *(m["path"] for m in entry["materials"])]:
                data = source.path(name).read_bytes()
                require(files.setdefault(name, data) == data, f"Changed material {name}")
        source.check_snapshot()
    FileLibrary(target).commit(entries, files)


def assemble(root):
    libraries = root / "research-libraries"
    reports = root / "verification/research-libraries"
    frozen = read(reports / "base/freeze.json")
    baseline = read(root / "baseline/noema-components/docs/qualification/freeze.json")
    require(frozen.keys() == baseline.keys() and len(frozen) == 63, "Unexpected base set")
    for key, previous in baseline.items():
        require(frozen[key]["revision"] == previous["revision"].rsplit(":", 1)[0] + ":6.0.0", key)
        require([c["id"] for c in frozen[key]["cases"]] == [c["id"] for c in previous["cases"]], key)
    result = {}
    previous_library = None
    for level, name in enumerate(("base", "A", "AB")):
        target = libraries / name
        freeze = reports / name / "freeze.json"
        if previous_library is not None:
            sealed = root / "motion" / name
            inventory = read(sealed / "freeze-stage.json")
            require(inventory["devices"] == name, name)
            for relative, sha in inventory["files"].items():
                require(digest((sealed / relative).read_bytes()) == "sha256:" + sha, relative)
            stage = read(sealed / "project/freeze.json")
            require(stage.keys() - frozen.keys() == set(COHORTS[level - 1]), name)
            incoming = inspect(sealed / "library", stage, level)
            for key, record in stage.items():
                require(frozen.setdefault(key, record) == record, f"Changed draft {key}")
            if not target.exists():
                with TemporaryDirectory(dir=libraries) as scratch:
                    pending = Path(scratch) / "library"
                    merge(previous_library, incoming, pending)
                    inspect(pending, frozen, level)
                    pending.rename(target)
            if not freeze.exists():
                write(freeze, frozen)
            require(read(freeze) == frozen, name)
        current = inspect(target, frozen, level)
        if previous_library is not None:
            require(current.entries == previous_library.entries | incoming.entries, name)
        previous_library = current
        result[name] = {
            "revisions": len(current.entries),
            "cases": sum(len(row["cases"]) for row in frozen.values()),
            "library": current.digest,
            "freeze": digest(freeze.read_bytes()),
        }
        print(name, result[name], flush=True)
    write(reports / "audit.json", result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    assemble(parser.parse_args().root.resolve())
