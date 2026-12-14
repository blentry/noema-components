"""Register and admit a batch in staging, or qualify a clone through the public Noema MCP."""

import argparse
import asyncio
import json
import os
import sys
import traceback
from contextlib import asynccontextmanager
from pathlib import Path
from time import monotonic

from catalog import digest, load, raw, write
from declaration import Revision, objective
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from review import review_batch


@asynccontextmanager
async def connect(root, library, store):
    server = StdioServerParameters(
        command=sys.executable,
        args=[
            "-m",
            "noema.mcp_server",
            "--workspace",
            str(store),
            "--library",
            str(library),
        ],
        env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
    )
    async with stdio_client(server) as streams, ClientSession(*streams) as session:
        await session.initialize()

        async def call(action, **params):
            response = await session.call_tool(action, dict(project_root=str(root), **params))
            if response.isError:
                raise RuntimeError(f"{action}: {str(response.content)[-2200:]}")
            return response.structuredContent["result"]

        yield call


def require(condition, message):
    if not condition:
        raise RuntimeError(str(message)[:1800])


def extra_digests(case, field):
    if not case.get("inputs"):
        return {}
    return {field: {name: digest(raw(value)) for name, value in case["inputs"].items()}}


async def publish(call, study, document):
    registered = await call("publish", kind="knowledge", document=document)
    require(registered["graph"] == study.graph and registered["kind"] == "knowledge", registered)
    preview = await call("admit", graph=study.graph, preview=True)
    require(
        preview["graph"] == study.graph and preview["preview"]
        and preview["digest"] == registered["digest"] and preview["status"] == "preview",
        preview,
    )
    candidates = preview["reuse_candidates"]
    missing = study.unreviewed(candidates)
    require(not missing, f"{study.key}: author comparison needed for {missing}")
    release = await call("admit", graph=study.graph, review=preview["review"], decision=study.decision)
    require(
        not release.get("preview")
        and release["graph"] == study.graph
        and release["digest"] == registered["digest"]
        and release["review"] == preview["review"]
        and release["reuse_candidates"] == candidates
        and release["admission"]["decision"] == study.decision
        and release["admission"]["review"] == preview["review"]
        and release["admission"]["reuse_candidates"] == candidates
        and "library.json" in release["library_files"],
        release,
    )
    return {
        "review": release["review"],
        "compared": [{k: c[k] for k in ("component", "graph")} for c in candidates],
        "graph": release["graph"],
        "digest": release["digest"],
        "admission_digest": release["admission"]["digest"],
        "files": release["library_files"],
    }


async def execute(call, study, scope, base, root, result):
    key = study.key
    candidates = (await call("discover", output=study.output))["candidates"]
    selected = {"component": study.component, "graph": study.graph}
    require(
        any(all(c[k] == v for k, v in selected.items()) for c in candidates),
        key + " not discoverable",
    )
    goal = base + "/goal"
    await call("publish", kind="goal", document=objective(study, goal))
    options = {"goal": goal, "knowledge_graphs": scope, "max_calls": 1}
    proposal = await call("propose", **options)
    require(
        proposal["status"] == "proposed"
        and any(c["calls"] == [selected] for c in proposal["candidates"]),
        proposal.get("near_matches", proposal),
    )
    plan = await call("check-plan", **options, candidate=[selected])
    require(
        plan["status"] == "ready" and plan["semantic_check"]["status"] == "consistent",
        plan,
    )
    result.update(
        goal=goal,
        proposal=proposal["proposal_graph"],
        plan=plan["plan_graph"],
        scope=scope,
    )
    for case in study.cases:
        name = case["id"]
        request = study.request(case)
        execution = base + "/run/" + study.case_id(case).split("/case/")[-1]
        run = await call(
            "run",
            plan=plan["plan_graph"],
            execution=execution,
            inputs={study.inputs[name]: value for name, value in {
                study.inp: request, **case.get("inputs", {})
            }.items()},
        )
        require(
            run["status"] == "completed" and run.get("accepted") is True,
            {k: v for k, v in run.items() if k != "data"},
        )
        answer = run["data"][study.output]
        path = root / "artifacts" / key / (name + ".json")
        write(path, answer)
        assessment = await call("assess", case=study.case_id(case), graphs=scope)
        require(
            assessment["status"] == "passed"
            and assessment["positive"] is True
            and assessment["component_graph"] == study.graph,
            assessment,
        )
        result["cases"].append(
            {
                "id": name,
                "execution": execution,
                "judgment": run["judgment"],
                "steps": run["steps"],
                "artifact": str(path.relative_to(root)),
                "artifact_sha256": digest(path.read_bytes()),
                "request_sha256": digest(raw(request)),
                **extra_digests(case, "inputs_sha256"),
                "case": study.case_id(case),
                "assessment": assessment,
            }
        )


async def main(args):
    root, library = args.project.resolve(), args.library.resolve()
    root.mkdir(exist_ok=True, parents=True)
    catalog = load(args.keys)
    failures, known, scopes = {}, set(), {}
    async with connect(root, library, root / ".noema/store") as call:
        project = await call("open-project")
        task = Path(project["tasks_dir"]) / "qualification.md"
        uid = project["project_id"] + "/qualification/"
        if not task.exists():
            task.write_text(
                "# Component qualification\n\nCheck each case against its fixed inputs and references. "
                "freeze.json records the scope before the run. See receipts/ for revisions, goals, "
                "plans, executions and judgments. Deliveries are in artifacts/. Review the scope "
                "of simulated and physical evidence separately.\n\n"
            )
        revisions = {}
        for key, study in catalog.items():
            item = Revision(study, catalog, root / "materials" / key)
            document = item.document()
            revisions[key] = item, document
            scopes[key] = sorted(
                {study.graph, *(g for dep in study.dependencies for g in scopes[dep])}
            )
        freeze = {
            key: {
                "revision": s.graph,
                "draft": digest(raw(revisions[key][1])),
                "case_source": digest((s.directory / "cases.json").read_bytes()),
                "sources": s.spec["sources"],
                "scope": s.spec["scope"],
                "cases": [
                    {k: c[k] for k in ("id", "basis", "atol", "rtol") if k in c}
                    | {
                        "input": digest(raw(s.request(c))),
                        **extra_digests(c, "inputs"),
                        "reference": digest(raw(c["expected"])),
                    }
                    for c in s.cases
                ],
            }
            for key, s in catalog.items()
        }
        if args.lock:
            locked = json.loads(args.lock.read_bytes())
            require(
                (args.keys or locked.keys() == freeze.keys())
                and all(locked.get(k) == v for k, v in freeze.items()),
                "Frozen implementation or case has changed",
            )
        frozen = root / "freeze.json"
        if frozen.exists():
            require(json.loads(frozen.read_bytes()) == freeze, f"Different campaign at {root}")
        if args.publish:
            review_batch(
                catalog,
                {k: doc for k, (_, doc) in revisions.items()},
                library,
                root / "review.json",
            )
        write(frozen, freeze)
        if args.publish:
            for revision, _ in revisions.values():
                for checksum, path in revision.files.items():
                    if checksum not in known:
                        stored = await call("blob", file=str(path.resolve()))
                        require(stored["ref"] == "urn:noema:blob:" + checksum, "Changed material: " + str(path))
                        known.add(checksum)
        roots = []
        for key, study in catalog.items():
            start = monotonic()
            base = uid + key + "/" + study.version
            result = {"graph": study.graph, "component": study.component, "cases": []}
            try:
                if args.publish:
                    _, document = revisions[key]
                    result["publication"] = await publish(call, study, document)
                if not args.only_publish:
                    await execute(call, study, scopes[key], base, root, result)
                    roots.extend([result["proposal"], result["goal"], result["plan"]])
                    for case in result["cases"]:
                        roots.extend([case["execution"], case["assessment"]["assessment_graph"]])
                write(root / "receipts" / (key + ".json"), result)
                line = f"- {key} · {base} · receipts/{key}.json\n"
                if line not in task.read_text():
                    with task.open("a") as out:
                        out.write(line)
                print(
                    f"OK {key} {len(result['cases'])} {monotonic() - start:.1f}s",
                    flush=True,
                )
            except (RuntimeError, ValueError, OSError) as exc:
                failures[key] = str(exc)
                print("FAIL", key, str(exc)[:680], flush=True)
                write(
                    root / "errors" / (key + ".json"),
                    {**result, "error": traceback.format_exc()},
                )
                if args.publish:
                    break
        if roots and not failures:
            exported = await call(
                "export-bundle",
                roots=sorted(set(roots)),
                directory=str(root / "evidence"),
            )
            write(root / "export.json", exported)
            print(
                f"Exported {exported['graphs']} graphs and {exported['blobs']} materials",
                flush=True,
            )
    if failures:
        raise SystemExit(f"Failed {list(failures)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("library", type=Path)
    parser.add_argument("--publish", action="store_true")
    parser.add_argument("--only-publish", action="store_true")
    parser.add_argument("--lock", type=Path)
    parser.add_argument("keys", nargs="*")
    args = parser.parse_intermixed_args()
    if args.only_publish and not args.publish:
        parser.error("--only-publish requires --publish")
    asyncio.run(main(args))
