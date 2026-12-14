"""Compare each author draft with the entire batch and optional read-only library."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from catalog import COHORTS, cohort, digest, load, raw, write
from declaration import Revision
from noema import graph_workspace as ws
from noema import ontology
from noema.file_library import FileLibrary
from noema.library_graph import related
from pyoxigraph import Literal, NamedNode, Quad, Store


def reference_graphs(store, library):
    # Reference graphs are evidence for comparison, not a request to register them.
    files = FileLibrary(library)
    files.check_execution(files.entries)
    for iri, entry in files.entries.items():
        graph = NamedNode(iri)
        rows = ws.jsonld(json.loads(files.path(entry["path"]).read_bytes()))
        if {q.graph_name for q in rows} != {graph} or ws.fingerprint(rows) != entry["digest"]:
            raise ValueError(f"Reference graph differs from manifest: {iri}")
        store.extend(rows)
        store.add(Quad(graph, ws.KIND, Literal(entry["kind"]), ws.REGISTRY))
    files.check_snapshot()


def compare(catalog, documents, library=None):
    store = Store()
    ontology.load(store)
    if library is not None:
        reference_graphs(store, library)
    drafts = {}
    for key, study in catalog.items():
        quads = ws.jsonld(documents[key])
        graph = NamedNode(study.graph)
        marker = Quad(graph, ws.KIND, Literal("knowledge"), ws.REGISTRY)
        if store.contains_named_graph(graph):
            original = store.quads_for_pattern(None, None, None, graph)
            normalized = Store()
            normalized.extend(quads)
            if ws.fingerprint(original) != ws.fingerprint(normalized):
                raise ValueError(f"Changed immutable draft: {study.graph}")
        else:
            store.extend(quads)
            store.add(marker)
        drafts[key] = quads, marker

    # Hide later contributions even when rechecking an already populated library.
    stages = {catalog[key].graph: cohort(key) for keys in COHORTS for key in keys if key in catalog}
    later = [q for q in store.quads_for_pattern(None, ws.KIND, Literal("knowledge"), ws.REGISTRY)
             if q.subject.value in stages]
    for marker in later:
        store.remove(marker)
    result = {}
    visible = 0
    for key in sorted(drafts, key=cohort):
        quads, marker = drafts[key]
        if cohort(key) > visible:
            store.extend(m for m in later if visible < stages[m.subject.value] <= cohort(key))
            visible = cohort(key)
        # Peers in the same stage must consider one another in both directions.
        store.remove(marker)
        candidates = related(store, quads)
        store.add(marker)
        study = catalog[key]
        result[key] = {
            "cohort": cohort(key),
            "graph": study.graph,
            "draft": digest(raw(documents[key])),
            "decision": study.decision,
            "compared": study.spec["compared"],
            "candidates": candidates,
            "missing": [
                {"component": component, "graph": graph}
                for component, graph in study.unreviewed(candidates)
            ],
        }
    return result


def review_batch(catalog, documents, library, path):
    report = compare(catalog, documents, library)
    write(path, report)
    missing = [k for k, v in report.items() if v["missing"]]
    if missing:
        raise ValueError(f"Author comparison needed for {missing}: {path}")
    print(f"Covered candidates for {len(report)} drafts: {path}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("library", type=Path, nargs="?")
    args = parser.parse_args()
    library = args.library.resolve() if args.library else None
    if library and not (library / "library.json").is_file():
        parser.error(f"No reference library at {library}")
    catalog = load()
    with TemporaryDirectory() as temporary:
        work = Path(temporary)
        documents = {
            key: Revision(study, catalog, work / key).document() for key, study in catalog.items()
        }
        review_batch(catalog, documents, library, args.report)


if __name__ == "__main__":
    main()
