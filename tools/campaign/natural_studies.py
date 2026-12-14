"""Ask for final results over MCP, branching on changed facts only."""

import argparse
import asyncio
import json
import math
from copy import deepcopy
from pathlib import Path

from catalog import AUTHORING, digest, raw, write
from qualify import connect, require
from study import advance

CONCEPT = "urn:noema:concept:"
EQUIPMENT = CONCEPT + "StorageEquipmentAndControl"
FEEDER = CONCEPT + "StorageFeederWindow"
DISPATCH = CONCEPT + "StorageDispatchPrices"
ACTIVE = CONCEPT + "StorageControlledGridExchange"
BASE = CONCEPT + "StorageDisabledGridExchange"
TARIFF = CONCEPT + "GridIntervalEnergyTariff"
BILL = CONCEPT + "StorageGridCostComparison"
BUDGET = CONCEPT + "StorageCostCeiling"
CHECKER = "urn:noema:component:storage-cost-ceiling"
QUESTION = {
    "methods": {
        CHECKER + ":6.0.0": "Recompute the metered invoice and compare active cost with the supplied ceiling."
    },
    "decide": [
        {
            "relation": "urn:noema:relation:within-cost-ceiling",
            "arguments": {"bill": BILL, "budget": BUDGET},
            "scope": CHECKER + "/scope",
        }
    ],
}
SAMPLING = CONCEPT + "ParticulateInstrumentSamplingReplayRequest"
CALIBRATE = CONCEPT + "SensorCalibrationIndependentTemporalHoldoutRequest"
MODEL = CONCEPT + "ParticulateLinearCalibrationWithHAC"
OBS = CONCEPT + "ParticulateHourlyCollocationObservations"
REPLAY = CONCEPT + "ParticulateInstrumentAcquisitionAndUncertaintyReport"


def fixture(directory, case_id):
    cases = json.loads((AUTHORING / directory / "cases.json").read_bytes())
    return next(case for case in cases if case["id"] == case_id)


def close(actual, expected, atol=1e-10):
    require(
        math.isclose(actual, expected, abs_tol=atol, rel_tol=1e-10), (actual, expected)
    )


def verify_route(receipt, count, *sources):
    expected = sorted((concept, prior["execution"]) for concept, prior in sources)
    found = sorted((item["concept"], item["execution"]) for item in receipt["reused"])
    require(
        receipt["count"] == count and found == expected,
        (receipt["goal"], receipt["calls"], found),
    )


def invoice(run):
    report = run["data"][BILL]
    return {k: report[k] for k in ("request", "inputs", "value")}


def verified_budget(run):
    (answer,) = run["decisions"]
    (proof,) = answer["evidence"]
    require(
        all(answer[k] == v for k, v in QUESTION["decide"][0].items())
        and answer["verdict"] == proof["verdict"] == "pass"
        and proof["graph"] in QUESTION["methods"]
        and proof["execution"] == run["execution"]
        and proof["checks"]
        and proof["basis"]
        and not proof["conditions"],
        answer,
    )
    return answer["verdict"]


async def storage(study):
    case = fixture(
        "earth/storage-inverter-grid", "half-hour-delay-capability-energy-guard"
    )
    feeder, prices = case["inputs"]["feeder"], case["inputs"]["dispatch_prices"]
    facts = {EQUIPMENT: case["request"], FEEDER: feeder, DISPATCH: prices}
    first, run = await study("storage", facts, target=BILL)
    verify_route(first, 3)
    initial = invoice(run)
    require(initial["request"] == prices, initial["request"])
    active, baseline = (initial["inputs"][key] for key in ("active", "baseline"))
    require(active["clock_s"] == baseline["clock_s"] == [0, 1800, 3600, 5400], active)
    require(active["network"] == baseline["network"] == feeder["network"], baseline)
    for p, ref in zip(
        active["grid_p_mw"],
        [0.001000003438, 0.002500031372, -0.000199995107],
        strict=True,
    ):
        close(p, ref)
    for p in baseline["grid_p_mw"]:
        close(p, 0.001000003438)
    original = initial["value"]
    close(original["active_cost"], 124.501594789, 1e-5)
    close(original["baseline_cost"], 60.500208002, 1e-5)
    close(original["savings"], -64.001386787, 1e-5)
    require(original["operating_status"] == "pass", original)

    # Keep the two prices different: a wrong connection must change the answer.
    tariff = dict(prices, buy_price_per_kwh=[100, 1, 1], sell_price_per_kwh=[80, 0, 0])
    schedule = dict(prices, buy_price_per_kwh=[90, 2, 2], sell_price_per_kwh=[75, 0, 0])
    loaded = deepcopy(feeder)
    loaded["network"]["loads"][0]["p_mw"] = [0.002, 0.001, 0.001]
    previous = first
    results = {"original": original}
    bills = {}
    for name, changes in (
        ("reprice", {TARIFF: tariff}),
        ("redispatch", {DISPATCH: schedule}),
        ("reload", {FEEDER: loaded}),
        ("rejudge", {BUDGET: {"max_active_cost": 102}}),
    ):
        question = QUESTION if name == "rejudge" else {}
        receipt, run = await study(name, changes, prior=previous, **question)
        bills[name] = updated = invoice(run)
        require(updated["request"] == tariff, updated["request"])
        facts = facts | changes
        cold, fresh = await study(
            "cold-" + name, facts, target=BILL, cold=True, **question
        )
        verify_route(cold, 4 if question else 3)
        require(
            raw(updated) == raw(invoice(fresh)),
            f"{name}: independent recomputation differs",
        )
        receipt["recalculation"] = {
            "execution": cold["execution"],
            "bill": digest(raw(updated)),
        }
        if name == "reprice":
            verify_route(receipt, 1, (ACTIVE, first), (BASE, first))
            require(updated["inputs"] == initial["inputs"], updated)
            close(updated["value"]["active_cost"], 51.250187588, 1e-5)
            close(updated["value"]["baseline_cost"], 51.000175340, 1e-5)
        elif name == "redispatch":
            verify_route(receipt, 2, (BASE, first))
            require(updated["inputs"]["baseline"] == baseline, updated)
            require(updated["inputs"]["active"] != active, updated)
            close(updated["value"]["active_cost"], 51.000186332, 1e-5)
            close(
                updated["value"]["baseline_cost"], results["reprice"]["baseline_cost"]
            )
        elif name == "reload":
            verify_route(receipt, 3)
            for key, meter in updated["inputs"].items():
                old = bills["redispatch"]["inputs"][key]
                require(
                    meter["network"] == loaded["network"]
                    and meter["grid_p_mw"] != old["grid_p_mw"],
                    meter,
                )
        else:
            verify_route(receipt, 1, (BILL, previous))
            require(updated == bills["reload"], updated)
            require(
                updated["value"]["active_cost"] <= facts[BUDGET]["max_active_cost"],
                updated,
            )
            receipt["verdict"] = verified_budget(run)
            require(receipt["verdict"] == verified_budget(fresh), name)
        results[name] = updated["value"]
        previous = receipt
    return results


async def instrument(study):
    first = fixture("integration/scientific-instrument", "m1-duty-cycle")
    calibration = fixture(
        "health/paqmon-holdout-calibration", "pm25-m1-independent-b2"
    )["request"]
    replay, run = await study(
        "instrument",
        {
            SAMPLING: first["request"],
            CALIBRATE: dict(calibration, holdout_end="2025-09-09 20:00:00"),
        },
        target=REPLAY,
    )
    verify_route(replay, 2)
    report = run["data"][REPLAY]
    require(report["inputs"]["observations"] == first["inputs"]["observations"], report)
    model = report["inputs"]["model"]
    require(
        report["value"]["decision"] == "pass" and report["value"]["model"] == model,
        report,
    )
    close(report["value"]["rmse"], first["expected"]["rmse"])

    later = fixture("integration/scientific-instrument", "m1-range")
    observations = later["inputs"]["observations"]
    reused, run = await study(
        "detached", {SAMPLING: later["request"], OBS: observations}, prior=replay
    )
    verify_route(reused, 1, (MODEL, replay))
    updated = run["data"][REPLAY]
    require(
        updated["inputs"] == {"model": model, "observations": observations}, updated
    )
    result = updated["value"]
    require(
        result["decision"] == "unknown" and result["samples"][2]["measurement"] is None,
        result,
    )
    close(result["rmse"], later["expected"]["rmse"])
    return {"first": report["value"]["decision"], "detached": result["decision"]}


async def main(root, library):
    root.mkdir(parents=True, exist_ok=True)
    require((library / "library.json").is_file(), "Supply a populated library")
    require(not any(root.iterdir()), "Use an empty engineering directory")
    async with connect(root, library, root / ".noema/store") as call:
        project = await call("open-project")
        note = Path(project["tasks_dir"]) / "natural-studies.md"
        note.write_text(
            "# Two simulation studies\n\nVary prices, loads and budget on one feeder, then repeat "
            "the calculations in a separate project. Replay two windows with the Bor calibration "
            "model. Results cover only these cases and do not qualify field performance. See natural/.\n\n"
        )
        receipts = {}

        async def study(name, facts, *, cold=False, **options):
            path = root / "natural" / name
            if cold:
                fresh = root / "controls" / name
                fresh.mkdir(parents=True)
                async with connect(
                    fresh, library, fresh / ".noema/store"
                ) as independent:
                    await independent("open-project")
                    result = await advance(independent, path, facts, **options)
            else:
                result = await advance(call, path, facts, **options)
            require(result[1]["accepted"] is True, result[0])
            receipts[name] = receipt = result[0]
            with note.open("a") as out:
                out.write(
                    f"- {name}: {receipt['goal']}, {receipt['plan']}, {receipt['execution']}\n"
                )
            return result

        results = {
            "storage": await storage(study),
            "instrument": await instrument(study),
        }
        write(root / "natural.json", {"receipts": receipts, **results})
        print(json.dumps(results, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("library", type=Path)
    args = parser.parse_args()
    asyncio.run(main(args.project.resolve(), args.library.resolve()))
