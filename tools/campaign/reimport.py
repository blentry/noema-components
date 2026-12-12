"""Reimport qualification evidence twice in fresh projects through Noema MCP."""

import argparse
import asyncio
import json
import sys
from pathlib import Path
from tempfile import mkdtemp
from urllib.parse import quote

from qualify import connect, require

N = "https://w3id.org/noema/"
TRUE = {"@type": "http://www.w3.org/2001/XMLSchema#boolean", "@value": "true"}


async def inspect(call, graph):
    document = (await call("inspect", graph=graph))["document"]
    require(len(document) == 1 and document[0]["@id"] == graph, graph)
    return {node["@id"]: node for node in document[0]["@graph"]}


def expect(node, prop, term):
    require(node.get(N + prop) == [term], f"{node['@id']} expected {prop} {term}")


async def accepted(call, execution, *, plan=None, judgment=None):
    nodes = await inspect(call, execution)
    root = nodes[execution]
    expect(root, "status", {"@value": "completed"})
    if plan is not None:
        expect(root, "executesPlan", {"@id": plan})
    if judgment is None:
        judgment = root[N + "judgment"][0]["@id"]
    expect(root, "judgment", {"@id": judgment})
    expect(nodes[judgment], "accepted", TRUE)


async def verify_case(call, receipt, case):
    assessment = case["assessment"]
    graph = assessment["assessment_graph"]
    revision = receipt["graph"]
    case_id = quote(case["id"], safe="")
    require(
        case["case"] == revision + "/case/" + case_id
        and case["execution"].endswith("/run/" + case_id)
        and assessment["component_graph"] == revision
        and assessment["status"] == "passed"
        and assessment["positive"] is True,
        f"Invalid qualification receipt for {case['case']}",
    )
    await accepted(
        call, case["execution"], plan=receipt["plan"], judgment=case["judgment"]
    )
    nodes = await inspect(call, graph)
    root = nodes[graph]
    expect(root, "status", {"@value": "passed"})
    expect(root, "execution", {"@id": assessment["execution"]})
    expect(root, "caseJudgment", {"@id": assessment["judgment"]})
    claims = {ref["@id"] for ref in root[N + "claimJudgment"]}
    require(claims and claims == set(assessment["claim_judgments"]), graph)
    for iri in claims | {assessment["judgment"]}:
        judgment = nodes[iri]
        expect(judgment, "case", {"@id": case["case"]})
        expect(judgment, "componentGraph", {"@id": revision})
        expect(judgment, "positive", TRUE)
        expect(judgment, "verdict", {"@value": "pass"})
    await accepted(call, assessment["execution"])


def receipts(project):
    freeze = json.loads((project / "freeze.json").read_bytes())
    files = {p.stem: p for p in (project / "receipts").glob("*.json")}
    require(files and files.keys() == freeze.keys(), f"Incomplete receipts: {project}")
    runs = set()
    for key, path in sorted(files.items()):
        receipt = json.loads(path.read_bytes())
        cases = receipt["cases"]
        require(
            cases
            and receipt["graph"] == freeze[key]["revision"]
            and sorted(c["id"] for c in cases)
            == sorted(c["id"] for c in freeze[key]["cases"]),
            f"Receipt differs from freeze: {path}",
        )
        for case in cases:
            require(case["execution"] not in runs, f"Duplicate execution: {path}")
            runs.add(case["execution"])
        yield key, receipt


async def verify(destination, project):
    evidence = project / "evidence"
    manifest = json.loads((evidence / "manifest.json").read_bytes())
    graphs = {entry["graph"] for entry in manifest["graphs"]}
    expected = {
        "roots": sorted(manifest["roots"]),
        "graphs": len(graphs),
        "blobs": len(manifest["blobs"]),
    }
    root = Path(mkdtemp(dir=destination, prefix=project.name + "-"))
    library = root / "library"
    library.mkdir()
    store = root / ".noema/store"
    async with connect(root, library, store) as call:
        await call("open-project")
        baseline = set((await call("inspect"))["graphs"])
        require(baseline.isdisjoint(graphs), f"Pre-existing evidence in {root}")
        first = await call("import-bundle", directory=str(evidence))
        require(first == expected, f"Incomplete import: {project}")
        imported = set((await call("inspect"))["graphs"])
        require(baseline | graphs <= imported, f"Missing graphs: {project}")

    # Reopen both the store and the file library in a new server process.
    counts = {}
    async with connect(root, library, store) as call:
        repeated = await call("import-bundle", directory=str(evidence))
        require(repeated == first, f"Import result changed: {project}")
        require(set((await call("inspect"))["graphs"]) == imported, root)
        for key, receipt in receipts(project):
            for case in receipt["cases"]:
                await verify_case(call, receipt, case)
            counts[key] = len(receipt["cases"])
    return {
        "project": str(project),
        "workspace": str(root),
        "graphs": first["graphs"],
        "blobs": first["blobs"],
        "repeated_import": True,
        "components": counts,
        "cases": sum(counts.values()),
    }


async def main(args):
    destination = args.destination.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    projects = []
    for project in args.projects:
        try:
            projects.append(await verify(destination, project.resolve()))
        except (
            ExceptionGroup,
            OSError,
            RuntimeError,
            ValueError,
            LookupError,
            TypeError,
        ) as exc:
            # MCP session teardown wraps tool errors in nested exception groups.
            while isinstance(exc, BaseExceptionGroup):
                exc = exc.exceptions[0]
            projects.append({"project": str(project), "error": str(exc)})
    passed = all("error" not in p for p in projects)
    report = {
        "status": "passed" if passed else "failed",
        "projects": projects,
        "cases": sum(p.get("cases", 0) for p in projects),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("projects", metavar="PROJECT", type=Path, nargs="+")
    sys.exit(asyncio.run(main(parser.parse_args())))
