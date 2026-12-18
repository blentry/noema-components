"""Explicit finite schedule wiring. No model fitting or schedule generation."""

from copy import deepcopy
import json
from pathlib import Path

from rotor import from_files


SCREEN = "urn:noema:component:held-schedule-screen"
COMPARISON = "urn:noema:component:engineering-study"
HERE = Path(__file__).resolve().parent
DOMAIN_INPUTS = ("model", "plans", "scenarios", "expected_scenario_ids", "constraints")


def pinned(component):
    return {"id": component.id, "revision": component.revision}


def qualification(case):
    model = {"A": [[0]], "state_units": ["m"], "dt_s": 1, "hold": "zoh", "conditions": [],
             "channels": [{"name": "rate", "column": [1], "unit": "m/s"}]}
    study = {"initial": [0], "cost_unit": "credit", "expected_scenario_ids": case["required"],
             "excluded": [], "scenarios": {"nominal": [{}]},
             "plans": {p: {"samples": [{"rate": case[p.lower()]}], "cost": c} for p, c in case["costs"].items()}}
    policy = {"state_names": ["height"], "dt_s": 1, "windows": [{
        "id": "terminal", "state": "height", "index": 0, "start_step": 1, "end_step": 1,
        "unit": "m", "min": case["demand"]}]}
    expected = {k: case[k] for k in ("status", "selected", "frontier", "costs")}
    expected["missing_scenario_ids"] = case["missing"]
    return {"id": case["id"], "basis": case["basis"], "inputs": {"model": model, "study": study, "policy": policy},
            "checker": {"kind": "python", "source": "oracle.py", "function": "check", "runtime": "/usr/bin/python3",
                        "parameters": {"reference": {"ends": case["ends"], "decision": expected}}}}


def run(name, file, function, inputs, *, independent=False):
    return {"id": name, "op": "run", "effect": "pure", "inputs": inputs,
            "driver": {"kind": "python", "source": file, "runtime": "/usr/bin/python3",
                       "function": function}, **({"independent": True} if independent else {})}


def window_files(held):
    """Bind the unmodified ordinary A functions and their claims inside each iteration."""
    steps, claims, report = from_files({"input": "trajectory"}, {"input": "policy"})
    trajectory = deepcopy(held.outputs["trajectory"])
    del trajectory["binding"]
    return {
        "format": "noema.component/1", "id": "urn:example:window-files", "version": "1",
        "title": "Check samples using the predecessor files", "scope": "Closed sample windows",
        "inputs": {"trajectory": trajectory, "policy": {"concept": "urn:example:Limits"}},
        "outputs": {"report": {"concept": "urn:example:WindowReport", "binding": report}},
        "process": steps, "claims": claims,
    }


def compose(held, comparison, limits):
    """Build both declarations from the same explicit connections and port contracts."""
    packaged = limits is not None
    model = {"input": "model"}
    policy = {"input": "policy"}
    study = {"input": "study"}
    pairs = {"step": "pairs"}
    rows = {"step": "rows"}
    trajectory = {"step": "simulate", "pointer": "/trajectory"}
    request = {"step": "criteria"}
    decision = {"step": "decision"}
    reviewed = {"step": "compare", "pointer": "/report/value"}
    controls = {"model": model, "policy": policy, "study": study}
    evidence = {**controls, "pairs": pairs, "rows": rows, "request": request,
                "comparison": reviewed, "decision": decision}
    process = [
        run("pairs", "arrange.py", "expand", {"model": model, "study": study}),
        {"op": "repeat", "id": "rows", "items": pairs, "max_iterations": 64,
         "body": [
             {"op": "call", "id": "simulate", "component": "dynamics", "effect": "pure",
              "inputs": {"model": model, "sequence": {"item": True, "pointer": "/sequence"}}},
             {"op": "call", "id": "assess", "component": "limits", "effect": "pure",
              "inputs": {"trajectory": trajectory, "policy": policy}},
         ],
         "result": {"object": {"plan": {"item": True, "pointer": "/plan"},
                               "scenario": {"item": True, "pointer": "/scenario"},
                               "trajectory": trajectory, "report": {"step": "assess", "pointer": "/report"}}}},
        run("criteria", "arrange.py", "criteria", {**controls, "rows": rows}),
        {"id": "compare", "op": "call", "component": "comparison", "effect": "external",
         "inputs": {"request": request}},
        run("decision", "arrange.py", "conclude", {"study": study, "comparison": reviewed}),
        run("reconcile", "verify.py", "check", evidence, independent=True),
    ]
    inputs = {
        "model": held.inputs["model"],
        "policy": limits.inputs["policy"] if packaged else {"concept": "urn:example:Limits"},
        "study": {"concept": "urn:noema:concept:HeldScheduleStudy", "schema": {
            "type": "object", "additionalProperties": False,
            "required": ["initial", "plans", "scenarios", "expected_scenario_ids", "cost_unit", "excluded"],
            "properties": {
                "initial": {"type": "array", "minItems": 1, "items": {"type": "number"}},
                "plans": {"type": "object", "minProperties": 1, "additionalProperties": {
                    "type": "object", "required": ["samples", "cost"], "additionalProperties": False,
                    "properties": {"samples": {"$ref": "#/$defs/series"}, "cost": {"type": "number", "minimum": 0}}}},
                "scenarios": {"type": "object", "additionalProperties": {"$ref": "#/$defs/series"}},
                "expected_scenario_ids": {"type": "array", "minItems": 1, "uniqueItems": True,
                                          "items": {"type": "string", "minLength": 1}},
                "cost_unit": {"type": "string", "minLength": 1},
                "excluded": {"type": "array", "items": {"type": "object", "required": ["plan", "scenario", "basis"]}},
            },
            "$defs": {"series": {"type": "array", "minItems": 1, "items": {
                "type": "object", "additionalProperties": {"type": "number"}}}},
        }},
    }
    result = {
        "format": "noema.component/1", "id": SCREEN if packaged else "urn:example:screen-files",
        "version": "1.0.0", "title": "Screen finite held-input schedules over named scenarios",
        "scope": "One supplied linear model, one initial state, at most 64 pairs and one cost unit. "
                 "Checks sample boundaries only. External exclusions are declared premises.",
        "promise": "Retain every evaluated pair and distinguish a unique minimum, tie, infeasibility and missing data.",
        "metadata": {"key": "held-schedule-screen", "aliases": ["finite schedule comparison", "多工况方案筛选"]},
        "dependencies": {"dynamics": pinned(held), "comparison": pinned(comparison),
                         "limits": pinned(limits) if packaged else "window/component.json"},
        "inputs": inputs,
        "outputs": {
            "rows": {"concept": "urn:noema:concept:ScreenedTrajectories", "binding": rows,
                     "schema": {"type": "array", "items": {"type": "object", "required": ["plan", "scenario", "trajectory", "report"]}}},
            "decision": {"concept": "urn:noema:concept:FiniteScheduleDecision", "binding": decision,
                         "schema": {"type": "object", "required": ["status", "frontier", "selected", "costs", "cost_unit",
                                                               "missing_scenario_ids", "physical_applicability"],
                                    "properties": {"status": {"enum": ["selected", "tie", "infeasible", "incomplete"]},
                                                   "physical_applicability": {"const": "unknown"}}}},
        },
        "process": process,
        "claims": [{"id": "joined-evidence", "independent": True, "checks": ["reconcile"],
                    "relation": "urn:noema:relation:finite-schedule-decision-reconciled",
                    "scope": "urn:noema:scope:declared-sampled-plans", "arguments": {**controls, "rows": rows, "decision": decision}}],
    }
    if packaged:
        result["materials"] = {"guide": "README.md", "license": "LICENSE"}
        table = json.loads((HERE / "methods/held-schedule-screen/cases.json").read_bytes())
        result["cases"] = [qualification(case) for case in table]
    return result


def definition(domain, screen, target):
    """Keep the physical conversion and the independent balance outside the common process."""
    ports = {name: {"concept": f"urn:example:{domain}:{name}",
                    "schema": {"type": "array" if name == "expected_scenario_ids" else "object"}}
             for name in DOMAIN_INPUTS}
    values = {name: {"input": name} for name in ports}
    calculation = {"step": "screen"}
    if domain == "tanks":
        calculation = {"object": {"rows": {"step": "screen", "pointer": "/rows"},
                                  "decision": {"step": "screen", "pointer": "/decision"},
                                  "excluded": {"step": "prepare", "pointer": "/study/excluded"}}}
    measured = {**values, "result": calculation}
    return {
        "format": "noema.component/1", "id": "urn:example:" + domain + "-schedules", "version": "1",
        "title": f"Compare {domain} schedules", "scope": "Simulation of the supplied SI conditions only.",
        "inputs": ports, "dependencies": {"screen": target},
        "process": [run("prepare", domain + ".py", "prepare", values),
                    {"op": "call", "id": "screen", "component": "screen", "effect": "external",
                     "inputs": {name: {"step": "prepare", "pointer": "/" + name} for name in screen["inputs"]}},
                    run("balance", domain + ".py", "account", measured)],
        "outputs": {**{name: {**port, "binding": {"step": "screen", "pointer": "/" + name}}
                       for name, port in screen["outputs"].items()},
                    "account": {"concept": "urn:example:" + domain + ":balance", "binding": {"step": "balance"}}},
        "claims": [{"id": "balance", "checks": ["balance"], "arguments": measured,
                    "relation": "urn:example:" + domain + ":balance-verified", "scope": "urn:example:simulation"}],
    }


def direct(engine, raw, domain):
    """The file-only path uses the same code and an ordinary Python loop."""
    local = engine.files["domain"]
    files = engine.files["screen"]
    args = engine.run(local, domain + ".py", "prepare", raw, {})
    model, study = args["model"], args["study"]
    pairs = engine.run(files, "arrange.py", "expand", {"model": model, "study": study}, {})
    rows = []
    for pair in pairs:
        trajectory = engine.trajectory(model, pair["sequence"])
        report = engine.limits(trajectory, args["policy"])
        rows.append({"plan": pair["plan"], "scenario": pair["scenario"], "trajectory": trajectory, "report": report})
    request = engine.run(files, "arrange.py", "criteria", {**args, "rows": rows}, {})
    comparison = engine.compare(request)
    decision = engine.run(files, "arrange.py", "conclude", {"study": study, "comparison": comparison}, {})
    summary = {"rows": rows, "decision": decision}
    joined = {**args, **summary, "pairs": pairs, "request": request, "comparison": comparison}
    if engine.run(files, "verify.py", "check", joined, {}) is not True:
        raise ValueError("Mismatched comparison evidence")
    observed = {**summary, "excluded": study["excluded"]} if domain == "tanks" else summary
    balance = engine.run(local, domain + ".py", "account", {**raw, "result": observed}, {})
    if balance["verdict"] != "pass":
        raise ValueError("Invalid physical balance")
    return {**summary, "account": balance}


if __name__ == "__main__":
    # Author the single ordinary declaration, copying exact upstream schemas.
    import argparse
    from noema import components
    from rotor import HELD, LIMITS

    parser = argparse.ArgumentParser()
    parser.add_argument("library", type=Path)
    parser.add_argument("limits_bundle", type=Path)
    args = parser.parse_args()
    declared = compose(components.resolve(HELD, [args.library]),
                       components.resolve(COMPARISON, [args.library]),
                       components.resolve(LIMITS, [args.limits_bundle]))
    target = HERE / "methods/held-schedule-screen/component.json"
    target.write_text(json.dumps(declared, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
