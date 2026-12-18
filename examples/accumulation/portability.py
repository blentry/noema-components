"""Remove the producer, then qualify, run and falsify a transferred process."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from noema import api

from experiment import HERE, copy_files, require, save
from rotor import LIMITS
from screening import SCREEN, definition


def operate(project, operation, **arguments):
    return api.operate(str(project), operation=operation, arguments=arguments)


def configure(project, python):
    api.open_project(str(project), workspace=str(project.parent))
    operate(project, "configure_runtime", profile="mechanics", python=str(python))


def physical_test(project, component, declaration):
    raw = json.loads((HERE / "reference/continuous-counterexample.json").read_bytes())
    request = {"model": raw["model"], "constraints": raw["constraints"],
               "plans": {"standby": raw["plan"]}, "expected_scenario_ids": ["draw"],
               "scenarios": {"draw": raw["scenario"]}}
    copy_files(HERE, project, ["tanks.py"])
    attached = definition("tanks", declaration, component)
    save(project / "component.json", attached)
    result = api.advance(str(project), request="interior", definition=attached, inputs=request,
                         simulation=True, detail=True)
    require(result["status"] == "completed" and result["acceptance"]["accepted"] is True, result.get("error"))
    output = result["outputs"]
    sampled, = output["rows"]
    balance, = output["account"]["balances"]
    peak, = balance["interior_violations"]
    require(sampled["report"]["verdict"] == "pass" and balance["first_sampled_bound_violation"] is None,
            "This counterexample must pass at the samples")
    require(not balance["physical_terminal_supported"] and peak["tank"] == 2 and peak["segment"] == 1
            and 0 < peak["offset_s"] < 1 and peak["volume_m3"] > raw["constraints"]["max_V2_m3"]
            and output["decision"]["status"] == "infeasible" and output["decision"]["selected"] is None,
            "A sampled success was treated as continuous feasibility")
    require(result["work"] and not result["reused"], "First physical study must use fresh evidence")
    review = api.inspect(str(project), run=result["run"], current=True)["current"]
    require(review["integrity"]["ok"] and not review["changes"] and not review["reexecuted"], review)
    return {"sampled": sampled["report"]["verdict"], "decision": output["decision"], "peak": peak,
            "run": result["run"], "integrity": review["integrity"], "record": result["record"]}


def exercise(bundle, destination, mechanics):
    destination.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory(prefix="origin-", dir=destination) as temp:
        origin = Path(temp)
        configure(origin, mechanics)
        prior = operate(origin, "import_bundle", bundle=str(bundle))
        api.open_project(str(origin), libraries=[prior["library"]])
        selected = api.inspect(str(origin), component=SCREEN)
        case = selected["definition"]["cases"][0]
        first = api.advance(str(origin), request="producer", component=selected["component"],
                            inputs=case["inputs"], simulation=True, detail=True)
        require(first["status"] == "completed" and first["acceptance"]["accepted"] is True, first.get("error"))
        save(destination / "producer.json", first)
        draft = operate(origin, "extract", run=first["run"], open_inputs=list(case["inputs"]))
        portable = operate(origin, "export_bundle", items=[draft["directory"]],
                           destination=str(destination / "portable"))
        require(not portable["runs"], "An extracted method copied earlier executions")
        group = operate(origin, "deliver", component=LIMITS, group="limits", destination=str(destination / "limits"))
    require(not origin.exists(), "The temporary producer was not removed")
    project = destination / "receiver"
    project.mkdir()
    configure(project, mechanics)
    imported = operate(project, "import_bundle", bundle=str(destination / "portable"))
    require(not imported["active_evidence"] and not imported["run_records"], "Transferred old results")
    api.open_project(str(project), libraries=[imported["library"]])
    screen = api.inspect(str(project), component=SCREEN)
    require(not any("default" in c or "default_source" in c for c in screen["definition"]["inputs"].values()),
            "An opened input retained the original observation")
    proof = physical_test(project, screen["component"], screen["definition"])
    qualified = {}
    for name in (LIMITS, SCREEN):
        suite = destination / name.rsplit(":", 1)[-1]
        suite.mkdir()
        configure(suite, mechanics)
        full = api.inspect(str(project), component=name)
        report = operate(suite, "qualify", component=full["component"], libraries=[imported["library"]])
        require(report["passed"] and report["case_count"] > 0, report)
        for row in report["cases"]:
            current = api.inspect(str(suite), run=row["run"], current=True)["current"]
            require(current["integrity"]["ok"] and not current["changes"] and not current["reexecuted"], row)
            row["integrity"] = current["integrity"]
        save(suite / "qualification.json", report)
        qualified[name] = report["case_count"]
    report = {"producer_removed": True, "source": selected["component"], "extracted": screen["component"],
              "active_evidence": False, "delivery": group["files"], "new_input": proof, "qualified": qualified}
    save(destination / "portability.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--mechanics", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(exercise(args.bundle.resolve(), args.destination.resolve(), args.mechanics.absolute())))
