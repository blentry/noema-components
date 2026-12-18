#!/usr/bin/python3
"""Accept explicit engineering study processes through the current public API."""

from __future__ import annotations

import argparse
import json
import math
from copy import deepcopy
from pathlib import Path

import product_replay
from noema import api
from noema.model import canonical, digest
from qualify_library import configure_runtimes

ROOT = Path(__file__).resolve().parents[1]
AUTHOR = ROOT / "authoring"


def fixture(folder, case_id):
    cases = json.loads((AUTHOR / folder / "component.json").read_bytes())["cases"]
    return next(case for case in cases if case["id"] == case_id)


def close(actual, expected, tolerance=1e-8):
    if not math.isclose(actual, expected, abs_tol=tolerance, rel_tol=1e-9):
        raise AssertionError((actual, expected))


def run(project, library, study, name, values, *, prior=None, answers=(), limits=None):
    project.mkdir(parents=True, exist_ok=True)
    return api.advance(
        str(project),
        request=name,
        component=study,
        inputs=values if prior is None else None,
        base=prior,
        action="start" if prior is None else "revise",
        change=None if prior is None else {"inputs": values},
        answers=list(answers),
        libraries=[str(library)],
        limits=limits,
        detail=True,
    )


def completed(result):
    if result["status"] != "completed":
        raise AssertionError(result)
    return result


def scientific_calls(result, paths):
    return sum(item["step"] in paths for item in result["work"])


def current_integrity(project, results):
    reviews = {}
    for result in results:
        review = api.inspect(str(project), run=result["run"], current=True)["current"]
        if not review["integrity"]["ok"] or review["reexecuted"] or review["changes"]:
            raise AssertionError({"run": result["run"], "integrity": review["integrity"],
                                  "changes": review["changes"], "reexecuted": review["reexecuted"]})
        reviews[result["run"]] = review["integrity"]
    return reviews


def storage(project, library):
    component = "urn:noema:study:storage-comparison"
    case = fixture(
        "earth/storage-inverter-grid", "half-hour-delay-capability-energy-guard"
    )
    inputs = case["inputs"]
    values = {
        "equipment": inputs["request"],
        "feeder": inputs["feeder"],
        "dispatch_prices": inputs["dispatch_prices"],
    }
    first = completed(run(project, library, component, "storage-initial", values))
    bill = first["outputs"]["bill"]
    active = first["outputs"]["active"]
    baseline = first["outputs"]["baseline"]
    close(bill["value"]["active_cost"], 124.501594789)
    close(bill["value"]["baseline_cost"], 60.500208002)
    close(active["grid_p_mw"][0], 0.001000003438)
    close(baseline["grid_p_mw"][0], 0.001000003438)

    tariff = dict(
        inputs["dispatch_prices"],
        buy_price_per_kwh=[100, 1, 1],
        sell_price_per_kwh=[80, 0, 0],
    )
    reprice = completed(
        run(
            project,
            library,
            component,
            "storage-reprice",
            {"settlement": tariff},
            prior=first["run"],
        )
    )
    close(reprice["outputs"]["bill"]["value"]["active_cost"], 51.250187588)
    if not any(item["step"] == "root/active/solve" for item in reprice["reused"]):
        raise AssertionError("Expected prior active trajectory reuse")

    dispatch = dict(
        inputs["dispatch_prices"],
        buy_price_per_kwh=[90, 2, 2],
        sell_price_per_kwh=[75, 0, 0],
    )
    redispatch = completed(
        run(
            project,
            library,
            component,
            "storage-redispatch",
            {"dispatch_prices": dispatch},
            prior=reprice["run"],
        )
    )
    close(redispatch["outputs"]["bill"]["value"]["active_cost"], 51.000186332)
    close(
        redispatch["outputs"]["bill"]["value"]["baseline_cost"],
        reprice["outputs"]["bill"]["value"]["baseline_cost"],
    )

    reload_feeder = deepcopy(inputs["feeder"])
    reload_feeder["network"]["loads"][0]["p_mw"] = [0.002, 0.001, 0.001]
    reload = completed(
        run(
            project,
            library,
            component,
            "storage-reload",
            {"feeder": reload_feeder},
            prior=redispatch["run"],
        )
    )
    limit = 102
    verdict = completed(
        run(
            project,
            library,
            component,
            "storage-limit",
            {"ceiling": {"max_active_cost": limit}},
            prior=reload["run"],
        )
    )
    ceiling = verdict["outputs"]["budget"]
    if ceiling["value"]["decision"]["verdict"] not in {"pass", "fail"}:
        raise AssertionError(ceiling)
    targets = [first, reprice, redispatch, reload, verdict]
    counts = [
        scientific_calls(
            item,
            {
                "root/active/solve",
                "root/baseline/solve",
                "root/invoice/solve",
                "root/budget/true/assess/solve",
            },
        )
        for item in targets
    ]
    if counts != [3, 1, 2, 3, 1]:
        raise AssertionError(counts)
    return {
        "targets": [first, reprice, redispatch, reload, verdict],
        "values": {
            "initial": bill["value"],
            "reprice": reprice["outputs"]["bill"]["value"],
            "redispatch": redispatch["outputs"]["bill"]["value"],
            "budget": ceiling["value"],
        },
        "calls": counts,
        "drivers": [item["counts"]["calls"] for item in targets],
        "integrity": current_integrity(project, targets),
    }


def instrument(project, library):
    component = "urn:noema:study:instrument-study"
    replay = fixture("integration/scientific-instrument", "m1-duty-cycle")
    calibration = fixture(
        "health/paqmon-holdout-calibration", "pm25-m1-independent-b2"
    )["inputs"]["request"]
    calibrate = dict(calibration, holdout_end="2025-09-09 20:00:00")
    first = completed(
        run(
            project,
            library,
            component,
            "instrument-initial",
            {
                "calibration": calibrate,
                "sampling": replay["inputs"]["request"],
                "observations": replay["inputs"]["observations"],
            },
        )
    )
    report = first["outputs"]["report"]
    if (
        report["value"]["decision"] != "pass"
        or report["value"]["model"] != first["outputs"]["model"]
    ):
        raise AssertionError(report)
    later = fixture("integration/scientific-instrument", "m1-range")
    follow = completed(
        run(
            project,
            library,
            component,
            "instrument-detached",
            {
                "sampling": later["inputs"]["request"],
                "observations": later["inputs"]["observations"],
            },
            prior=first["run"],
        )
    )
    result = follow["outputs"]["report"]
    if (
        result["value"]["decision"] != "unknown"
        or result["inputs"]["model"] != report["inputs"]["model"]
    ):
        raise AssertionError(result)
    close(result["value"]["rmse"], later["checker"]["parameters"]["reference"]["rmse"])
    counts = [
        scientific_calls(value, {"root/calibration/solve", "root/instrument/solve"})
        for value in (first, follow)
    ]
    if counts != [2, 1]:
        raise AssertionError(counts)
    return {
        "initial": first,
        "detached": follow,
        "decisions": [report["value"]["decision"], result["value"]["decision"]],
        "calls": counts,
        "drivers": [first["counts"]["calls"], follow["counts"]["calls"]],
    }


def factory(project, library):
    component = "urn:noema:study:factory-study"
    results = []
    for name, hours, point, bound, cost, basis in (
        ("factory-three", 3, {"make": 1, "buy": 1}, "5/2", 3, "integer_ceiling"),
        ("factory-four", 4, {"make": 2, "buy": 0}, "2", 2, "matching_bound"),
    ):
        result = completed(
            run(
                project,
                library,
                component,
                name,
                {"order": {"order_batches": 2, "available_hours": hours}},
            )
        )
        candidate = result["outputs"]["candidate"]
        proof = result["outputs"]["proof"]
        model = result["outputs"]["model"]
        if candidate["point"] != point or candidate["cost"] != cost:
            raise AssertionError(candidate)
        if (
            proof["value"]["optimal"]["basis"] != basis
            or str(proof["value"]["lower_bound"]["value"]) != bound
        ):
            raise AssertionError(proof)
        if model["constraints"]["labour"]["rhs"] != hours:
            raise AssertionError(model)
        results.append(result)
    counts = [
        scientific_calls(
            value, {"root/model/solve", "root/solver/solve", "root/proof/solve"}
        )
        for value in results
    ]
    if counts != [3, 3]:
        raise AssertionError(counts)
    return {"targets": results, "costs": [3, 2], "calls": counts}


def water(project, library):
    component = "urn:noema:study:water-study"
    case = fixture("earth/water-exchange-certificate", "exchange-threshold")
    inputs = {
        "facts": case["inputs"]["request"],
        "schedule": case["inputs"]["schedule"],
        "interval": {"lower": 2, "upper": 5},
    }
    waiting = run(project, library, component, "water-mixed", inputs)
    if waiting["status"] != "waiting":
        raise AssertionError(waiting)
    (question,) = waiting["questions"]
    if question["detail"]["context"]["question"]["given"] != {
        "urn:noema:concept:SecondDayWaterPriceThreshold": 3,
    }:
        raise AssertionError(question)
    observation = {
        "verdict": "pass",
        "source": "urn:water:observation:price-quote",
        "role": "author",
        "respondent": "urn:noema:author:local-engineering",
        "basis": "An independently supplied second-day tariff quote is 4 currency/m3.",
        "conditions": ["This source is an author-supplied observation."],
    }
    result = api.advance(
        str(project),
        detail=True,
        request="water-answer",
        action="resume",
        run=waiting["run"],
        answers=[
            {
                "question": question["id"],
                "value": observation,
                "source": observation["source"],
                "basis": observation["basis"],
                "conditions": observation["conditions"],
            }
        ],
    )
    completed(result)
    outputs = result["outputs"]
    if (
        outputs["actual"]["conclusion"] != "pass"
        or outputs["actual"]["evidence_verdict"] != "conditional"
    ):
        raise AssertionError(outputs)
    quote = outputs["report"]["value"]
    if quote["all_prices"]["verdict"] != "fail" or quote["cost"]["verdict"] != "pass":
        raise AssertionError(quote)
    if not result["conditions"]:
        raise AssertionError("An unverified observation lost its conditions")
    if any(item["step"].endswith("/solve") for item in result["work"]):
        raise AssertionError(
            "Answering the question must preserve original scientific executions"
        )
    return {"waiting": waiting, "answered": result, "conditions": result["conditions"],
            "integrity": current_integrity(project, [result])}


def held(project, library):
    problem = json.loads((AUTHOR / "motion/transfer/problem.json").read_bytes())
    result = completed(
        run(
            project,
            library,
            "urn:noema:study:held-sequence",
            "held-sequence",
            {
                "model": problem["model"],
                "sequence": problem["sequence"],
            },
        )
    )
    judgments = result["judgments"]
    if len(judgments) != 3 or any(value["verdict"] != "pass" for value in judgments):
        raise AssertionError(judgments)
    if (
        "report" in result["outputs"]
        or result["outputs"]["trajectory"]["states"][0]
        != problem["sequence"]["initial"]
    ):
        raise AssertionError(result)
    return result


def motion(project, library):
    targets, products, interactions, goals = {}, {}, {}, {}
    physicals = {}
    for label, device, key in (
        ("A", "linear", "motion-linear"),
        ("B", "rotary", "motion-rotary"),
        ("C", "transmission", "motion-transmission"),
    ):
        declaration = json.loads(
            (AUTHOR / "motion" / key / "component.json").read_bytes()
        )
        physical = declaration["cases"][0]["inputs"]["request"]
        physicals[label] = physical
        partial = run(
            project, library, "urn:noema:study:motion-control", "motion-" + label + "-partial",
            {"device": device, "goal": "obtain_compliant"},
        )
        if partial["status"] != "waiting" or partial["work"]:
            raise AssertionError(partial)
        (question,) = partial["questions"]
        port = declaration["inputs"]["request"]
        if question["detail"]["contract"]["concept"] != port["concept"]:
            raise AssertionError(question)
        answered = completed(api.advance(
            str(project), request="motion-" + label + "-answer", action="resume", run=partial["run"],
            answers=[{"question": question["id"], "value": physical,
                      "source": "urn:noema:fixture:" + key,
                      "basis": "Author supplied the selected physical model. Source authenticity is unverified.",
                      "conditions": []}], detail=True,
        ))
        if answered["acceptance"]["accepted"] is not None or not answered["conditions"]:
            raise AssertionError("An answered physical observation lost its evidence conditions")
        interactions[label] = {"waiting": partial, "answered": answered}
        result = completed(
            run(
                project, library, "urn:noema:study:motion-control", "motion-" + label,
                {"device": device, device: physical, "goal": "obtain_compliant"},
            )
        )
        if result["acceptance"]["accepted"] is not True:
            raise AssertionError(result)
        design = result["outputs"]["design"]["value"]
        report = result["outputs"]["verification"]["value"]
        if report["decision"]["verdict"] != "pass":
            raise AssertionError(report["metrics"])
        model = result["outputs"]["model"]
        products[label] = product_replay.motion(
            project / "products" / label,
            {"physical": physical, "design": model["design"], "bench": model["bench"]},
            design,
            report,
        )
        targets[label] = result
    incumbent = {
        "sha256": "34d9585bbded3db922608bbc516fb9bbea4887f09e2f066841f8afeeba7e1321",
        "controller": {
            "A": [[0]],
            "B": [[0, 1]],
            "C": [300],
            "D": [16, -316],
            "limit": 5,
            "dt_s": 0.005,
        },
    }
    rigid = targets["B"]["outputs"]["design"]["value"]
    for name, source, design in (
        ("incumbent", AUTHOR / "motion/motion-transmission/incumbent.py", incumbent),
        ("rigid", project / "products/B/controller.py", rigid),
    ):
        result = completed(
            run(
                project,
                library,
                "urn:noema:study:motion-control",
                "motion-" + name,
                {
                    "device": "transmission",
                    "transmission": physicals["C"],
                    "controller": design["controller"],
                    "goal": "evaluate",
                },
            )
        )
        report = result["outputs"]["verification"]["value"]
        if report["decision"]["verdict"] != "fail":
            raise AssertionError(report["metrics"])
        if result["acceptance"]["accepted"] is not True:
            raise AssertionError("A correctly checked negative evaluation was rejected")
        compliance = completed(run(
            project, library, "urn:noema:study:motion-control", "motion-" + name + "-compliance",
            {"goal": "obtain_compliant"}, prior=result["run"],
        ))
        if compliance["acceptance"]["accepted"] is not False or any(
                item["step"].endswith("/solve") for item in compliance["work"]):
            raise AssertionError(compliance)
        goals[name] = compliance
        products[name] = product_replay.motion_contrast(
            project / "products/C", name, source, design, report
        )
        targets[name] = result
    return {
        "targets": targets,
        "products": products,
        "interactions": interactions,
        "compliance": goals,
        "integrity": current_integrity(project, [*targets.values(), *goals.values(),
            *(item["answered"] for item in interactions.values())]),
        "interaction_calls": {
            key: {"new": len(item["answered"]["work"]), "reused": len(item["answered"]["reused"]),
                  "accepted": item["answered"]["acceptance"]["accepted"], "conditions": item["answered"]["conditions"]}
            for key, item in interactions.items()
        },
        "fixture_basis": "Separate fresh runs use the unchanged known scientific fixtures. Answered observations remain conditional.",
        "calls": [
            sum(item["step"].endswith("/solve") for item in result["work"])
            for result in targets.values()
        ],
    }


def main(project, library, runtime_root):
    project, library = Path(project).resolve(), Path(library).resolve()
    project.mkdir(parents=True, exist_ok=True)
    api.open_project(str(project), libraries=[str(library)])
    configure_runtimes(project, runtime_root)
    results = {
        "storage": storage(project, library),
        "instrument": instrument(project, library),
        "factory": factory(project, library),
        "water": water(project, library),
        "held": held(project, library),
        "motion": motion(project, library),
    }
    result = {
        "format": "noema.study-acceptance/1",
        "library_digest": digest((library / "library.json").read_bytes()),
        "results": results,
    }
    (project / "acceptance.json").write_bytes(canonical(result))
    print(
        json.dumps(
            {
                key: {"calls": value.get("calls"), "decisions": value.get("decisions")}
                for key, value in results.items()
            },
            sort_keys=True,
        )
    )


def parser():
    value = argparse.ArgumentParser(description=__doc__)
    value.add_argument("project", type=Path)
    value.add_argument("library", type=Path)
    value.add_argument("--runtime-root", type=Path)
    return value


if __name__ == "__main__":
    arguments = parser().parse_args()
    main(arguments.project, arguments.library, arguments.runtime_root)
