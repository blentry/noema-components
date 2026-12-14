"""Compare two pinned heat-pump policies using checked trajectories from controlled reads."""

import argparse
import asyncio
import inspect
import math
from pathlib import Path

from accept_products import LOOP, POLICIES, check_variant, register
from catalog import digest, load, raw, write
from qualify import connect, require
from study import lineage


BASE = "urn:noema:comparison:heat-pump:"
CHOICE = BASE + "trajectory"
OBSERVED = BASE + "regime"
OUTPUT = BASE + "metrics"
LIMITS = {
    "electricity_kwh": (38.5, "kWh"),
    "occupied_comfort_degree_hours": (18, "K.h"),
}
SCENARIOS = ("feedback", "clock_fault")


def measure(data, parameters):
    runs = data["trajectory"]["value"]["scenarios"]
    (case,) = [item for item in runs if item["scenario"] == data["regime"]]
    return {"metrics": {k: case["metrics"][k] for k in parameters["keys"]}}


def integrate(data, parameters):
    """Recompute the two integrals from the observations, independently of reported metrics."""
    import math

    del parameters
    cases = data["trajectory"]["value"]["scenarios"]
    (case,) = [s for s in cases if s["scenario"] == data["regime"]]
    readings = case["series"]
    if len(readings) != 97 or [r["time_s"] for r in readings] != list(range(0, 86401, 900)):
        return False
    power, degrees = [], []
    for start, end in zip(readings, readings[1:]):
        for item in (start, end):
            power.append(
                sum(item[k] for k in ("compressor_power_w", "fan_power_w", "emission_pump_power_w"))
            )
            if 28800 <= start["time_s"] < 64800:
                t = item["zone_temperature_k"] - 273.15
                degrees.append(max(20 - t, 0, t - 26))
    return math.isclose(
        math.fsum(power) / 8000, data["metrics"]["electricity_kwh"], abs_tol=1e-9
    ) and math.isclose(
        math.fsum(degrees) / 8, data["metrics"]["occupied_comfort_degree_hours"], abs_tol=1e-9
    )


async def publish_measures(call, path, loop):
    async def source(fn):
        entry = path / (fn.__name__ + ".py")
        entry.write_text(inspect.getsource(fn), encoding="utf-8")
        result = await call("blob", file=str(entry))
        require(result["ref"] == "urn:noema:blob:" + digest(entry.read_bytes()), entry)
        return {"source": result["ref"], "effect": "pure", "function": fn.__name__}

    spec = {
        "component": BASE + "evaluate",
        "version": "1",
        "effect": "pure",
        "scope": "One checked 24 h simulation, 900 s samples, occupied from 8 to 18 h",
        "promise": "Return the energy and discomfort in the specified regime",
        "verification": "Integrate power and comfort limits independently over the time series",
        "inputs": [
            {
                "name": "trajectory",
                "concept": loop.output,
                "requiredGraph": loop.graph,
                "requiredComponent": loop.component,
            },
            {
                "name": "regime",
                "concept": OBSERVED,
                "valueType": "string",
                "schema": {"type": "string", "enum": list(SCENARIOS)},
            },
        ],
        "outputs": [
            {
                "name": "metrics",
                "concept": OUTPUT,
                "schema": {
                    "type": "object",
                    "required": list(LIMITS),
                    "properties": {k: {"type": "number"} for k in LIMITS},
                },
                "fields": [
                    {"pointer": "/" + k, "unitCode": unit} for k, (_, unit) in LIMITS.items()
                ],
            }
        ],
        "dependencies": {"closed_loop": loop.graph},
        "execution": {
            "mode": "bound",
            **await source(measure),
            "parameters": {"keys": list(LIMITS)},
            "checker": await source(integrate),
        },
    }
    draft = await call("draft-component", spec=spec)
    await call("publish", kind="knowledge", document=draft["document"])
    return draft["graph"]


async def prepare(call, root, catalog, goal):
    loop = catalog[LOOP]
    scope = [s.graph for s in catalog.values()]
    sample = {"time_s": 0, "predicted_zone_temperature_c": 18.0, "occupied": True}
    request = loop.cases[0]["request"]
    fixture = loop.directory / request["ifc_path"]
    pinned = (await call("blob", file=str(fixture)))["ref"]
    require(pinned == "urn:noema:blob:" + digest(fixture.read_bytes()), fixture)
    inputs = [
        {"concept": loop.input, "value": request},
        {"concept": catalog[POLICIES[0]].input, "value": {"samples": [sample]}},
    ]
    draft = await call(
        "draft-goal", goal=goal, simulation=True, requires=[loop.output], available=inputs
    )
    await call("publish", kind="goal", document=draft["document"])
    options = {"goal": goal, "knowledge_graphs": scope, "max_calls": 2}
    proposal = await call("propose", **options)
    checked = {
        key: await check_variant(call, options, draft["inputs"], proposal, [catalog[key], loop])
        for key in POLICIES
    }
    records = {}
    for key, case in zip(POLICIES, loop.cases, strict=True):
        path = root / "preparations" / key
        inputs, output, entry = checked[key]
        plan = (await call("inspect", graph=entry["plan"]))["document"]
        write(path / "plan-graph.json", plan)
        judgement = await call("assess", case=loop.case_id(case), graphs=scope)
        write(path / "assessment.json", judgement)
        require(
            judgement["status"] == "passed"
            and judgement["positive"] is True
            and judgement["component_graph"] == judgement["implementation_graph"] == loop.graph
            and judgement["scope"] == loop.case_id(case) + "/scope"
            and judgement["grade"] >= 2
            and not judgement["limits"]
            and judgement["claim_results"]
            and all(c["positive"] and c["execution_judgment"] for c in judgement["claim_results"]),
            judgement,
        )
        run = await call("run", plan=entry["plan"], execution=entry["execution"], inputs=inputs)
        write(path / "run.json", run)
        require(run["status"] == "completed" and run["accepted"] is True, run.get("reason"))
        report = run["data"][output]
        actual = report["value"]
        policy = actual["used_policy"]
        require(
            report["request"] == request == case["request"]
            and report["inputs"]["policy"] == policy == case["inputs"]["policy"]
            and policy["digest"] == digest((catalog[key].directory / "run.py").read_bytes()),
            key,
        )
        require([s["policy_calls"] for s in actual["scenarios"]] == [0, 96, 96], key)
        require(actual["scenarios"][2]["metrics"]["rejected_sensor_samples"] == 56, key)
        for scenario in actual["scenarios"]:
            expected = case["expected"]["scenarios"][scenario["scenario"]]
            for field, value in expected.items():
                require(
                    math.isclose(
                        scenario["metrics"][field],
                        value,
                        rel_tol=case["rtol"],
                        abs_tol=case["atol"],
                    ),
                    (key, field),
                )
        records[key] = {
            **entry,
            "judgment": run["judgment"],
            "policy": policy,
            "ifc": pinned,
            "case": loop.case_id(case),
            "assessment": judgement,
            "output": output,
            "report_digest": digest(raw(report)),
        }
    for field in ("execution", "scope", "assessment_graph"):
        require(len({v["assessment"][field] for v in records.values()}) == len(POLICIES), field)
    return records


def question(records):
    return {
        "request": "comparison/policies",
        "simulation": True,
        "want": [OUTPUT],
        "study": {
            "choice": CHOICE,
            "scenarios": [
                {"name": BASE + name, "given": {OBSERVED: name}, "available": [OBSERVED]}
                for name in SCENARIOS
            ],
            "depends_on": [OBSERVED],
            "options": [
                {
                    "name": row["policy"]["implementation"],
                    "given": [
                        {
                            "concept": row["output"],
                            "name": CHOICE,
                            "execution": row["execution"],
                            "key": row["output"],
                        }
                    ],
                }
                for row in records.values()
            ],
            "metrics": [
                {
                    "name": BASE + k,
                    "pointer": "/" + k,
                    "output": OUTPUT,
                    "unitCode": unit,
                    "max": limit,
                }
                for k, (limit, unit) in LIMITS.items()
            ],
        },
    }


async def compare(call, path, catalog, preparations, evaluator):
    request = question(preparations)
    write(path / "request.json", request)
    summary = await call("advance", **request)
    write(path / "advance.json", summary)
    records = await call("inspect", receipt=summary["receipt"], view="records")
    write(path / "records.json", records)
    require(
        summary["status"] == "completed" and summary["accepted"] is True, summary.get("questions")
    )
    study = summary["study"]
    require(
        study == records["study"] and study["complete"] and records["request"] == request, study
    )
    require(
        len(records["rounds"])
        == len(set(summary["plans"]))
        == len(set(summary["executions"]))
        == 4,
        study,
    )
    for i, (row, plan_record) in enumerate(zip(study["rows"], records["rounds"], strict=True)):
        scenario = SCENARIOS[i // 2]
        key = POLICIES[i % 2]
        source = preparations[key]
        case = catalog[LOOP].cases[i % 2]
        plan, run = plan_record["plan"], plan_record["run"]
        name = plan["plan_graph"]
        document = (await call("inspect", graph=name))["document"]
        write(path / "rounds" / str(i) / "plan-graph.json", document)
        require(
            lineage(document, name)
            == [
                {
                    "execution": source["execution"],
                    "key": source["output"],
                    "concept": source["output"],
                }
            ],
            name,
        )
        require(
            name == summary["plans"][i] == run["plan"]
            and plan["status"] == "ready"
            and not plan.get("unverified")
            and [s["graph"] for s in plan["submitted_calls"]] == [evaluator]
            and run["execution"] == summary["executions"][i]
            and run["accepted"] is True,
            name,
        )
        require(
            digest(raw(run["data"][CHOICE])) == source["report_digest"]
            and run["data"][OBSERVED] == scenario
            and row["plans"] == [name]
            and row["executions"] == [run["execution"]],
            name,
        )
        require(
            row["scenario"] == BASE + scenario
            and row["option"] == source["policy"]["implementation"],
            row,
        )
        for k, (bound, unit) in LIMITS.items():
            measured = row["measurements"][BASE + k]
            value = run["data"][OUTPUT][k]
            require(
                measured == {"value": value, "unitCode": unit, "meets": value <= bound}
                and math.isclose(
                    value,
                    case["expected"]["scenarios"][scenario][k],
                    rel_tol=case["rtol"],
                    abs_tol=case["atol"],
                ),
                measured,
            )
    require([r["verdict"] for r in study["rows"]] == ["fail", "pass", "pass", "fail"], study)
    require(
        study["shared"]["verdict"] == "fail"
        and study["per_scenario"]["verdict"] == study["adjustable"]["verdict"] == "pass",
        study,
    )
    exported = await call(
        "export-bundle", roots=[summary["receipt"]], directory=str(path / "evidence")
    )
    write(path / "export.json", exported)
    return {k: summary[k] for k in ("receipt", "plans", "executions", "proposals", "study")}


async def main(root, library):
    root.mkdir(parents=True, exist_ok=True)
    require(not any(root.iterdir()), "Use an empty project directory")
    catalog = load([LOOP])
    async with connect(root, library or root / ".noema/library", root / ".noema/store") as call:
        project = await call("open-project")
        if not library:
            await register(call, catalog, root)
        preparations = await prepare(
            call, root, catalog, project["project_id"] + "/controlled-read"
        )
        write(root / "preparations.json", preparations)
        roots = {
            value
            for item in preparations.values()
            for value in (
                item["goal"],
                item["proposal"],
                item["plan"],
                item["execution"],
                item["assessment"]["assessment_graph"],
            )
        }
        prepared = root / "preparations"
        exported = await call(
            "export-bundle", roots=sorted(roots), directory=str(prepared / "evidence")
        )
        write(prepared / "export.json", exported)
        evaluator = await publish_measures(call, root, catalog[LOOP])
        result = await compare(
            call, root / "comparison" / "policies", catalog, preparations, evaluator
        )
        write(
            root / "comparison.json",
            {"preparations": preparations, "receipts": {"policies": result}},
        )
    print("Verified two strategies across two regimes.", root / "comparison.json", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--library", type=Path)
    args = parser.parse_args()
    asyncio.run(main(args.project.resolve(), args.library.resolve() if args.library else None))
