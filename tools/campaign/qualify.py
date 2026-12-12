"""Publish in a staging library or qualify a clone, through the public Noema MCP."""

import argparse
import asyncio
import json
import os
import sys
import traceback
from contextlib import asynccontextmanager
from pathlib import Path
from time import monotonic

from catalog import ALIASES, digest, load, raw
from declaration import Revision, objective
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    tmp.write_text(
        json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"
    )
    tmp.replace(path)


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


async def publish(call, study, document):
    before = await call("discover", output=study.output)
    other = [c["graph"] for c in before["candidates"] if c["component"] != study.component]
    require(not other, f"Review existing providers before release: {other}")
    draft = {"kind": "knowledge", "document": document}
    preview = await call("publish", **draft, preview=True)
    compared = [c["graph"] for c in preview["reuse_candidates"]]
    unexpected = set(compared) - {c["graph"] for c in before["candidates"]}
    require(not unexpected, f"Additional comparison needed for {study.key}: {unexpected}")
    reason = study.spec["promise"]
    revision = study.key in ALIASES or "revision_reason" in study.spec
    if study.chain:
        reason += " 复用上游实算结果并检查跨组件接口。"
    elif revision:
        reason += " " + study.spec.get(
            "revision_reason", "修订端口与独立验证，资格材料随版本固定。"
        )
    release = await call(
        "publish",
        **draft,
        review=preview["review"],
        decision={
            "author": "urn:noema:author:local-engineering",
            "choice": "compose" if study.chain else "revise" if revision else "create",
            "reason": reason,
            "boundary": study.spec["scope"],
            "evidence_limits": "仅覆盖所列固定材料的本机计算和对照。" + study.spec["verification"],
        },
    )
    require(
        release.get("review") == preview["review"]
        and not release.get("preview")
        and "library.json" in release["library_files"],
        release,
    )
    return {
        "review": release["review"],
        "compared": compared,
        "graph": release["graph"],
        "digest": release["digest"],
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
            inputs={study.input: request},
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
                "# 首批组件资格验收\n\n逐项按固定输入与参考核对。本轮界限由 freeze.json 预先记录。"
                "各修订、目标、计划、执行与判断见 receipts/。交付物存放在 artifacts/。"
                "仿真和实物的证据范围分别审阅。\n\n"
            )
        revisions = {}
        for key, study in catalog.items():
            item = Revision(study, catalog, root / "materials" / key)
            document = item.document()
            revisions[key] = item, document
            scopes[key] = sorted(
                {
                    study.graph,
                    *item.pins,
                    *(g for dep in item.pins for g in scopes[dep]),
                }
            )
            scopes[study.graph] = scopes[key]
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
                all(locked[k] == v for k, v in freeze.items()),
                "Frozen implementation or case has changed",
            )
        write(root / "freeze.json", freeze)
        if args.publish:
            for revision, _ in revisions.values():
                for checksum, path in revision.files.items():
                    if checksum not in known:
                        stored = await call("blob", file=str(path.resolve()))
                        require(stored["ref"] == checksum, "Changed material: " + str(path))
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
                with task.open("a") as out:
                    out.write(f"- {key} · {base} · receipts/{key}.json\n")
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
    asyncio.run(main(parser.parse_intermixed_args()))
