"""Answer the same checked price question in three separate research branches."""

import argparse
import asyncio
import json
from pathlib import Path

from catalog import raw, write
from qualify import connect, require
from water_study import CONCEPT, PRICE, REL


def decision(summary, relation):
    (item,) = [d for d in summary["decisions"] if d["relation"] == REL + relation]
    return item


def check(summary, parent, observation):
    original = decision(parent, "optimal")
    answer = decision(summary, "optimal")
    direction = observation["verdict"]
    expected = "conditional" if observation["role"] == "ai" else direction
    require(answer["proposition"] == original["proposition"], answer)
    require(answer["verdict"] == expected, answer)
    require(decision(summary, "optimal-for-all-prices")["verdict"] == "fail", summary)
    require(decision(summary, "cost-consistent")["verdict"] == "pass", summary)
    evidence = [p for p in answer["evidence"] if p.get("condition_answer", {}).get("observation") == observation]
    require(any(p["verdict"] == direction and p["checks"] for p in evidence), answer)
    if expected == "conditional":
        require(answer["direction"] == direction, answer)
        limits = {*observation["conditions"], observation["question"]}
        require(limits <= set(answer["conditions"]), answer)
    return expected


async def main(root, library):
    original = json.loads((root / "water/mixed/advance.json").read_bytes())
    require(decision(original, "optimal")["verdict"] == "unknown", original)
    (question,) = [q for q in original["questions"] if q.get("concept") == PRICE and "condition" in q]
    require(question["condition"]["relation"] == REL + "at-least"
            and question["given"] == {CONCEPT + "SecondDayWaterPriceThreshold": 3}, question)
    receipts = {}
    async with connect(root, library, root / ".noema/store") as call:
        await call("open-project")
        for name, role, direction, conditions in (
            ("author", "author", "pass", []),
            ("ai", "ai", "pass", ["The provisional quotation still applies at settlement."]),
            ("opposite", "author", "fail", []),
        ):
            path = root / "answers" / name
            observation = {
                "question": question["id"], "role": role, "respondent": "urn:noema:study:" + role,
                "source": "urn:noema:study:hypothetical-offer:" + name,
                "basis": "The simulated offer is " + ("at least 3." if direction == "pass" else "below 3."),
                "conditions": conditions, "verdict": direction,
            }
            request = {"request": "answers/" + name, "base": original["receipt"], "observations": [observation]}
            write(path / "request.json", request)
            summary = await call("advance", **request)
            write(path / "advance.json", summary)
            receipt = summary["receipt"]
            records = await call("inspect", receipt=receipt, view="records")
            write(path / "records.json", records)
            require(raw(request) == raw(records["request"]), name)
            require(summary["base"] == original["receipt"] and summary == await call("advance", **request), name)
            verdict = check(summary, original, observation)
            exported = await call("export-bundle", roots=[receipt], directory=str(path / "evidence"))
            write(path / "export.json", exported)
            receipts[name] = {"receipt": receipt, "verdict": verdict}
            print(name, verdict, receipt, flush=True)
        require(len({original["receipt"], *(item["receipt"] for item in receipts.values())}) == 4, receipts)
        require(await call("inspect", receipt=original["receipt"]) == original, "Changed original receipt")
    write(root / "answers.json", {"base": original["receipt"], "question": question["id"], "receipts": receipts})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("library", type=Path)
    args = parser.parse_args()
    asyncio.run(main(args.project.resolve(), args.library.resolve()))
