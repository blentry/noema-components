"""Ask whether a whole-batch plan is optimal, then change only the available hours."""

import argparse
import asyncio
import json
from pathlib import Path

from catalog import write
from qualify import connect, require
from study import advance

REQUEST = "urn:noema:concept:FactoryBatchRequest"
MODEL = "urn:noema:concept:FiniteLinearProgram"
CANDIDATE = "urn:noema:concept:FiniteLinearCandidate"
PROOF = "urn:noema:concept:FiniteLinearProof"
METHOD = "urn:noema:component:finite-linear-proof:6.0.0"
QUESTION = {
    "relation": "urn:noema:relation:optimal",
    "arguments": {"model": MODEL, "candidate": CANDIDATE},
    "scope": "urn:noema:scope:bounded-linear",
}


def verify(run, hours):
    (answer,) = run["decisions"]
    require(run["status"] == "completed" and run["accepted"] is True, answer)
    require(all(answer[k] == v for k, v in QUESTION.items()), answer)
    require(answer["verdict"] == "pass" and answer["evidence"], answer)
    data = run["data"]
    proof = data[PROOF]["value"]
    for key in ("feasible", "cost", "integer_cost", "lower_bound", "optimal"):
        require(proof[key]["verdict"] == "pass", proof)
    expected, bound, cost, basis = {
        3: ({"make": 1, "buy": 1}, "5/2", 3, "integer_ceiling"),
        4: ({"make": 2, "buy": 0}, 2, 2, "matching_bound"),
    }[hours]
    require(
        data[CANDIDATE]["point"] == expected and data[CANDIDATE]["cost"] == cost,
        data[CANDIDATE],
    )
    require(data[MODEL]["constraints"]["labour"]["rhs"] == hours, data[MODEL])
    require(
        proof["cost"]["value"] == cost and proof["lower_bound"]["value"] == bound, proof
    )
    require(
        proof["optimal"]["basis"] == basis and proof["optimal"]["bound"] == cost, proof
    )
    require(
        any(
            e["graph"] == METHOD
            and e["execution"] == run["execution"]
            and e["checks"]
            and e["basis"] == basis
            for e in answer["evidence"]
        ),
        answer,
    )
    return {
        "point": expected,
        "lower_bound": bound,
        "cost": cost,
        "basis": basis,
        "proposition": answer["proposition"],
    }


async def study(call, root):
    await call("open-project")
    receipts, results = {}, {}
    for name, hours in (("three-hours", 3), ("four-hours", 4)):
        order = {"order_batches": 2, "available_hours": hours}
        demand = {"prior": receipts["three-hours"]} if receipts else {
            "decide": [QUESTION],
            "methods": {METHOD: "Recheck the integer batch solution against an exact rational bound."},
        }
        receipt, run = await advance(call, root / "factory" / name, {REQUEST: order}, **demand)
        receipts[name] = receipt
        calls = receipt["calls"]
        require(not receipt["reused"], receipt)
        require(
            [c["graph"] for c in calls]
            == [
                "urn:noema:component:factory-batch-model:6.0.0",
                "urn:noema:component:finite-linear-solve:6.0.0",
                METHOD,
            ],
            calls,
        )
        results[name] = verify(run, hours)
    require(
        results["three-hours"]["proposition"] != results["four-hours"]["proposition"],
        results,
    )
    write(root / "factory.json", {"receipts": receipts, "results": results})
    print(json.dumps(results, sort_keys=True), flush=True)


async def main(root, library):
    root.mkdir(parents=True, exist_ok=True)
    require((library / "library.json").is_file(), "Supply a populated library")
    require(not any(root.iterdir()), "Use an empty engineering directory")
    async with connect(root, library, root / ".noema/store") as call:
        await study(call, root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("library", type=Path)
    args = parser.parse_args()
    asyncio.run(main(args.project.resolve(), args.library.resolve()))
