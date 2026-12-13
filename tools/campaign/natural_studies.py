"""Exercise storage and instrument composition through MCP in an independent project."""

import argparse
import asyncio
import json
import math
from pathlib import Path

from catalog import AUTHORING, write
from qualify import connect, require

CONCEPT = "urn:noema:concept:"
SCENARIO = CONCEPT + "StorageInverterACGridIntegrationRequest"
ACTIVE = CONCEPT + "StorageControlledGridExchange"
BASE = CONCEPT + "StorageDisabledGridExchange"
TARIFF = CONCEPT + "GridIntervalEnergyTariff"
BILL = CONCEPT + "StorageGridCostComparison"
SAMPLING = CONCEPT + "ParticulateInstrumentSamplingReplayRequest"
CALIBRATE = CONCEPT + "SensorCalibrationIndependentTemporalHoldoutRequest"
MODEL = CONCEPT + "ParticulateLinearCalibrationWithHAC"
OBS = CONCEPT + "ParticulateHourlyCollocationObservations"
REPLAY = CONCEPT + "ParticulateInstrumentAcquisitionAndUncertaintyReport"


def fixture(directory, case_id):
    cases = json.loads((AUTHORING / directory / "cases.json").read_bytes())
    return next(case for case in cases if case["id"] == case_id)


def value(concept, obj):
    return {"concept": concept, "value": obj}


def previous(source, concept):
    return {"concept": concept, "execution": source["execution"], "key": concept}


def close(actual, expected, atol=1e-10):
    require(math.isclose(actual, expected, abs_tol=atol, rel_tol=1e-10), (actual, expected))


def choose(proposal, available):
    # Recomputing a baseline can give the same numbers. Demand its actual prior delivery.
    history = {(s["execution"], s["concept"]) for s in available if "execution" in s}
    eligible = []
    for candidate in proposal["candidates"]:
        used = {
            (binding["execution"], binding["data_key"])
            for step in candidate["steps"]
            for binding in step["inputs"]
            if "execution" in binding
        }
        if used == history:
            eligible.append(candidate)
    require(eligible, f"No route consumes the requested history: {history}")
    return min(eligible, key=lambda c: (len(c["calls"]), c["id"]))


async def storage(study):
    scenario = fixture("earth/storage-inverter-grid", "half-hour-delay-capability-energy-guard")[
        "request"
    ]
    first = await study("storage", [BILL, ACTIVE, BASE], [value(SCENARIO, scenario)])
    data = first["data"]
    active, baseline = data[ACTIVE], data[BASE]
    require(data[BILL]["inputs"] == {"active": active, "baseline": baseline}, data[BILL])
    require(active["clock_s"] == baseline["clock_s"] == [0, 1800, 3600, 5400], active)
    require(active["network"] == baseline["network"] == scenario["network"], baseline)
    for p, ref in zip(
        active["grid_p_mw"], [0.001000003438, 0.002500031372, -0.000199995107], strict=True
    ):
        close(p, ref)
    for p in baseline["grid_p_mw"]:
        close(p, 0.001000003438)
    bill = data[BILL]["value"]
    close(bill["active_cost"], 124.501594789, 1e-5)
    close(bill["baseline_cost"], 60.500208002, 1e-5)
    close(bill["savings"], -64.001386787, 1e-5)
    require(first["count"] == 3 and bill["operating_status"] == "pass", bill)

    prices = {"buy_price_per_kwh": [100, 1, 1], "sell_price_per_kwh": [80, 0, 0]}
    tariff = dict(prices, clock_s=[0, 1800, 3600, 5400])
    fixed = await study(
        "reprice",
        [BILL],
        [previous(first, ACTIVE), previous(first, BASE), value(TARIFF, tariff)],
        first,
    )
    priced = fixed["data"][BILL]
    require(fixed["count"] == 1 and priced["inputs"] == data[BILL]["inputs"], priced)
    require(priced["request"] == tariff, priced)
    close(priced["value"]["active_cost"], 51.250187588, 1e-5)
    close(priced["value"]["baseline_cost"], 51.000175340, 1e-5)

    changed = dict(scenario, battery_request=scenario["battery_request"] | prices)
    scheduled = await study(
        "redispatch",
        [BILL, ACTIVE],
        [value(SCENARIO, changed), previous(first, BASE)],
        first,
    )
    new = scheduled["data"][BILL]
    require(scheduled["count"] == 2 and new["inputs"]["baseline"] == baseline, new)
    require(new["request"] == tariff and new["inputs"]["active"] != active, new)
    # No profitable energy shift now. Delayed Q = [0, 2.5, -1] kvar still changes losses.
    for p, ref in zip(
        new["inputs"]["active"]["grid_p_mw"],
        [0.001000003438, 0.001000020793, 0.001000008066],
        strict=True,
    ):
        close(p, ref)
    close(new["value"]["active_cost"], 51.000186332, 1e-5)
    close(new["value"]["baseline_cost"], priced["value"]["baseline_cost"])
    return {"original": bill, "reprice": priced["value"], "redispatch": new["value"]}


async def instrument(study):
    first = fixture("integration/scientific-instrument", "m1-duty-cycle")
    calibration = fixture("health/paqmon-holdout-calibration", "pm25-m1-independent-b2")["request"]
    calibration = dict(calibration, holdout_end="2025-09-09 20:00:00")
    replay = await study(
        "instrument",
        [REPLAY, MODEL, OBS],
        [value(SAMPLING, first["request"]), value(CALIBRATE, calibration)],
    )
    data = replay["data"]
    report = data[REPLAY]
    require(replay["count"] == 2 and data[OBS] == first["inputs"]["observations"], report)
    require(report["inputs"] == {"model": data[MODEL], "observations": data[OBS]}, report)
    require(
        report["value"]["decision"] == "pass" and report["value"]["model"] == data[MODEL], report
    )
    close(report["value"]["rmse"], first["expected"]["rmse"])

    later = fixture("integration/scientific-instrument", "m1-range")
    observations = later["inputs"]["observations"]
    reused = await study(
        "detached",
        [REPLAY],
        [value(SAMPLING, later["request"]), previous(replay, MODEL), value(OBS, observations)],
        replay,
    )
    updated = reused["data"][REPLAY]
    require(reused["count"] == 1 and updated["inputs"]["model"] == data[MODEL], updated)
    require(updated["inputs"]["observations"] == observations != data[OBS], updated)
    result = updated["value"]
    require(result["decision"] == "unknown" and result["samples"][2]["measurement"] is None, result)
    close(result["rmse"], later["expected"]["rmse"])
    return {"first": report["value"]["decision"], "detached": result["decision"]}


async def main(root, library):
    root.mkdir(parents=True, exist_ok=True)
    require((library / "library.json").is_file(), "Supply a populated library")
    async with connect(root, library, root / ".noema/store") as call:
        project = await call("open-project")
        note = Path(project["tasks_dir"]) / "natural-studies.md"
        note.write_text(
            "# 两个新目标的仿真验收\n\n按同一馈线改价，区分沿用轨迹与重新调度；"
            "用 Bor 校准模型回放两个时窗。仅检验固定工况，不作现场合格判断。详见 natural/。\n\n"
        )
        receipts = {}

        async def study(name, requires, available, prior=None):
            prefix = project["project_id"] + "/natural/" + name
            goal = prefix + "/goal"
            options = {"revises": prior["goal"]} if prior else {}
            draft = await call(
                "draft-goal",
                goal=goal,
                requires=requires,
                available=available,
                simulation=True,
                **options,
            )
            require(not draft["missing_values"], draft["missing_values"])
            require(
                draft["inputs"] == {s["concept"]: s["value"] for s in available if "value" in s},
                draft,
            )
            await call("publish", kind="goal", document=draft["document"])
            proposal = await call("propose", goal=goal)
            path = root / "natural" / name
            write(path / "draft.json", draft)
            write(path / "proposal.json", proposal)
            require(proposal["status"] == "proposed" and proposal["candidates"], proposal)
            chosen = choose(proposal, available)
            candidate = chosen["calls"]
            plan = await call("check-plan", goal=goal, candidate=candidate)
            write(path / "plan.json", plan)
            require(plan["status"] == "ready" and not plan.get("unverified"), plan)
            run = await call(
                "run", plan=plan["plan_graph"], execution=prefix + "/run", inputs=draft["inputs"]
            )
            write(path / "run.json", run)
            require(
                run["status"] == "completed" and run["accepted"] is True,
                {k: v for k, v in run.items() if k != "data"},
            )
            receipt = {
                "goal": goal,
                "proposal": proposal["proposal_graph"],
                "candidate": chosen["id"],
                "plan": plan["plan_graph"],
                "calls": candidate,
                "count": len(candidate),
                "steps": run["steps"],
                "execution": run["execution"],
                "judgment": run["judgment"],
                "reused": [s for s in available if "execution" in s],
            }
            receipts[name] = receipt
            with note.open("a") as out:
                out.write(f"- {name}: {goal}, {plan['plan_graph']}, {run['execution']}\n")
            print(f"{name}: {len(candidate)} calls, {run['steps']} steps", flush=True)
            return dict(receipt, data=run["data"])

        results = {"storage": await storage(study), "instrument": await instrument(study)}
        write(root / "natural.json", {"receipts": receipts, **results})
        print(json.dumps(results, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("library", type=Path)
    args = parser.parse_args()
    asyncio.run(main(args.project.resolve(), args.library.resolve()))
