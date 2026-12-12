"""Exercise the engineering-study clarification across two real MCP sessions."""

import argparse
import asyncio
import json
from copy import deepcopy
from pathlib import Path

from catalog import STUDY, digest, load
from declaration import NAMESPACE, objective
from qualify import connect, require, write


def fixture(study):
    case = next(c for c in study.cases if c["id"] == "dominance")
    frozen = json.loads((study.directory / "handoff.json").read_bytes())
    require(case["expected"]["frontier"] == [frozen["expected"]], frozen)
    return case, frozen["request"], frozen["answer"]


async def refused(call, job, answer, expected):
    try:
        await call("resume", **job, answer=answer)
    except RuntimeError as exc:
        require(expected in str(exc), exc)
        return str(exc)
    raise RuntimeError(f"Expected refusal: {expected}")


async def main(root, library):
    root.mkdir(parents=True, exist_ok=True)
    store = root / ".noema/store"
    catalog = load([STUDY])
    study = catalog[STUDY]
    case, request, reply = fixture(study)
    scope = sorted(s.graph for s in catalog.values())
    async with connect(root, library, store) as call:
        project = await call("open-project")
        candidates = (await call("discover", output=study.output))["candidates"]
        require(any(c["graph"] == study.graph for c in candidates), candidates)
        (Path(project["tasks_dir"]) / "handoff.md").write_text(
            "# 恒温箱方案比较\n\n补充功耗上限后恢复执行。固定答复、来源和选型见 handoff.json。\n"
        )
        base = project["project_id"] + "/handoff/" + STUDY
        goal = base + "/goal"
        await call("publish", kind="goal", document=objective(study, goal))
        options = {"goal": goal, "knowledge_graphs": scope, "max_calls": 1}
        candidate = [{"component": study.component, "graph": study.graph}]
        proposal = await call("propose", **options)
        require(
            proposal["status"] == "proposed"
            and any(c["calls"] == candidate for c in proposal["candidates"]),
            proposal,
        )
        plan = await call("check-plan", **options, candidate=candidate)
        require(plan["status"] == "ready", plan)
        job = {"plan": plan["plan_graph"], "execution": base + "/run"}
        waiting = await call("run", **job, inputs={study.input: request})
        require(waiting["status"] == "waiting", waiting)
        (handoff,) = waiting["handoffs"]
        require(
            handoff["request"] == waiting["request"]
            and handoff["key"] == "answer"
            and handoff["question"] != handoff["key"],
            handoff,
        )
        wrong = await refused(
            call,
            job,
            {"request": base + "/wrong", "value": reply},
            "Answer does not identify an outstanding request",
        )
        require(await call("resume", **job) == waiting, "Wrong request changed wait")

    async with connect(root, library, store) as call:
        require(await call("resume", **job) == waiting, "Wait changed on restart")
        answer = {"request": waiting["request"], "value": reply}
        done = await call("resume", **job, answer=answer)
        require(done["status"] == "completed" and done["accepted"] is True, done)
        report = done["data"][study.output]
        require(report["request"] == dict(study.request(case), decision=reply), report)
        result = report["value"]
        require(
            result["frontier"] == ["A"]
            and result["status"] == "eligible"
            and all(result[k] == v for k, v in case["expected"].items()),
            result,
        )
        replay = await call("resume", **job, answer=answer)
        require(replay == done, "Identical replay changed execution")
        changed = deepcopy(answer)
        changed["value"]["P"]["rule"]["max"] = 4
        conflict = await refused(call, job, changed, "Conflicting replay of an answered request")
        require(await call("resume", **job) == done, "Conflict changed execution")
        roots = [goal, proposal["proposal_graph"], job["plan"], job["execution"]]
        evidence = root / "evidence"
        exported = await call("export-bundle", roots=roots, directory=str(evidence))
        manifest = json.loads((evidence / "manifest.json").read_bytes())
        graphs = {g["graph"]: evidence / g["path"] for g in manifest["graphs"]}
        require(
            set(manifest["roots"]) == set(roots)
            and set(graphs).issuperset(roots + scope)
            and len(graphs) == exported["graphs"]
            and len(manifest["blobs"]) == exported["blobs"] > 0,
            exported,
        )
        for blob in manifest["blobs"]:
            require(digest((evidence / blob["path"]).read_bytes()) == blob["digest"], blob)
        journal = json.loads(graphs[job["execution"]].read_bytes())
        receipts = [
            json.loads(value["@value"])
            for graph in journal
            if graph["@id"] == job["execution"]
            for node in graph["@graph"]
            if node["@id"] == answer["request"]
            for value in node[NAMESPACE + "answerValue"]
        ]
        require(receipts == [reply], "Exported answer differs from fixed reply")
        write(root / "export.json", exported)
        write(
            root / "handoff.json",
            {
                **job,
                "goal": goal,
                "proposal": proposal["proposal_graph"],
                "case": study.case_id(case),
                "input": request,
                "handoff": handoff,
                "wrong_request_error": wrong,
                "restart_preserved_wait": True,
                "answer": answer,
                "identical_replay": True,
                "conflict_error": conflict,
                "chosen": result["frontier"][0],
                "completed": done,
                "export": exported,
            },
        )
        print(f"OK {STUDY} chosen A, {done['steps']} steps, {exported['graphs']} graphs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("library", type=Path)
    args = parser.parse_args()
    asyncio.run(main(args.project.resolve(), args.library.resolve()))
