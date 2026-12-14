"""Run one public advance and preserve its independent low-level records."""

from catalog import raw, write
from qualify import require
from reimport import N


def lineage(document, plan):
    nodes = {node["@id"]: node for node in document[0]["@graph"]}
    result = []
    for edge in nodes[plan].get(N + "stageInput", []):
        item = nodes[edge["@id"]]
        result.append(
            {
                "execution": item[N + "fromExecution"][0]["@id"],
                "key": item[N + "fromKey"][0]["@id"],
                "concept": item[N + "actualConcept"][0]["@id"],
            }
        )
    return sorted(result, key=raw)


async def advance(call, path, facts, *, target=None, prior=None, decide=None, methods=None):
    request = {"request": f"{path.parent.name}/{path.name}"}
    if prior:
        request.update(base=prior["receipt"], change=facts)
    else:
        request.update(given=facts, simulation=True)
        if target:
            request["want"] = [target]
    if decide is not None:
        request["decide"] = decide
    if methods:
        request.update(adopt=list(methods), adoption_basis=methods)

    write(path / "request.json", request)
    summary = await call("advance", **request)
    write(path / "advance.json", summary)
    receipt = summary["receipt"]
    records = await call("inspect", receipt=receipt, view="records")
    write(path / "records.json", records)
    require(raw(records["request"]) == raw(request), path)
    require(summary["status"] == "completed", (path, summary.get("questions"), summary.get("reason")))
    require(len(records["rounds"]) == 1, (path, summary["plans"]))
    (record,) = records["rounds"]
    for name in ("draft", "proposal", "plan", "run"):
        write(path / (name + ".json"), record[name])
    draft, proposal, plan, run = (record[k] for k in ("draft", "proposal", "plan", "run"))
    (graph,) = summary["plans"]
    document = (await call("inspect", graph=graph))["document"]
    write(path / "plan-graph.json", document)
    exported = await call("export-bundle", roots=[receipt], directory=str(path / "evidence"))
    write(path / "export.json", exported)

    require(not draft["missing_values"] and not draft["conflicts"], path)
    if prior:
        require(set(draft["revision"]["changed_inputs"]) == set(facts), draft["revision"])
    require(
        draft["document"]["@id"] == summary["goal"] == plan["goal"]
        and proposal["status"] == "proposed"
        and [proposal["proposal_graph"]] == summary["proposals"]
        and plan["status"] == "ready" and not plan.get("unverified")
        and plan["plan_graph"] == graph == run["plan"],
        path,
    )
    calls = summary["work"]
    reused = lineage(document, graph)
    require(
        any(c["id"] == plan["selected"] and c["calls"] == calls for c in proposal["candidates"])
        and calls == plan["submitted_calls"]
        and reused == sorted(summary["reused"], key=raw)
        and [run["execution"]] == summary["executions"]
        and all(run[k] == summary[k] for k in ("status", "accepted", "judgment"))
        and all(run.get(k, []) == summary[k] for k in ("decisions", "activities", "claim_results")),
        (path, calls, reused),
    )
    for key, value in summary["outputs"].items():
        require(raw(value) == raw(run["data"][key]), (path, key))
    result = {k: summary[k] for k in ("receipt", "goal", "judgment")}
    result.update(proposal=proposal["proposal_graph"], plan=graph, execution=run["execution"])
    result.update(candidate=plan["selected"], calls=calls, count=len(calls), steps=run["steps"], reused=reused)
    print(f"{path.name}: {len(calls)} calls, {run['steps']} steps", flush=True)
    return result, run
