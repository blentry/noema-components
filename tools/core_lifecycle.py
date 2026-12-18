#!/usr/bin/python3
"""Audit a small explicit lifecycle and an equally supplied direct-code baseline.

This generated heat-balance fixture is local validation data. It adds no published
domain component and makes no measurement of human effort or natural AI behavior.
"""

from __future__ import annotations

import argparse
import ast
import json
import subprocess
import sys
import time
from copy import deepcopy
from pathlib import Path

from noema import api
from noema.model import canonical, digest

COMPUTE = '''"""Local validation fixture with energy in J and heat capacity in J/K."""

def rise(inputs, parameters):
    return inputs["energy_j"] / inputs["capacity_j_per_k"]

def alternate(inputs, parameters):
    half = inputs["energy_j"] / 2
    return (half + half) / inputs["capacity_j_per_k"]
'''
CHECK = '''"""Independently recompute the expected temperature rise and test a ceiling."""

def check(inputs, parameters):
    reference = inputs["energy_j"] / inputs["capacity_j_per_k"]
    return abs(inputs["rise_k"] - reference) <= 1e-12 and reference <= inputs["ceiling_k"]
'''
SCRIPTS = {"calorimetry.py": COMPUTE, "check.py": CHECK}
SOURCE = "urn:noema:fixture:local-calorimetry"
WORKER = '''import importlib.util, json, sys
spec = importlib.util.spec_from_file_location("fixture", sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
print(json.dumps(getattr(module, sys.argv[2])(json.loads(sys.argv[3]), {}), allow_nan=False))
'''
REOPEN = '''import json, sys
from noema import api
project, run = sys.argv[1:]
opened = api.open_project(project)
result = api.advance(project, request="reopen", action="revise", base=run, detail=True)
review = api.inspect(project, run=result["run"], current=True)
print(json.dumps({"result":result,"current":review["current"],"recent":opened["recent"]}))
'''


def port(concept, unit, *, positive=False):
    schema = {"type": "number"}
    if positive:
        schema["exclusiveMinimum"] = 0
    return {"concept": "urn:noema:fixture:" + concept, "schema": schema,
            "semantics": {"unitCode": unit}}


def fixture():
    definition = {
        "format": "noema.component/1", "id": "urn:noema:fixture:heat-lifecycle",
        "version": "1", "title": "Local calorimetry lifecycle fixture",
        "scope": "Constant positive heat capacity, no losses, scalar temperature rise in K",
        "inputs": {"energy_j": port("Energy", "J"),
                   "capacity_j_per_k": port("HeatCapacity", "J/K", positive=True)},
        "outputs": {"rise_k": {**port("TemperatureRise", "K"), "binding": {"step": "compute"}}},
        "process": [{"id": "compute", "op": "run", "effect": "pure",
            "driver": {"kind": "python", "source": "calorimetry.py", "function": "rise",
                       "runtime": sys.executable},
            "inputs": {name: {"input": name} for name in ("energy_j", "capacity_j_per_k")}}],
        "claims": [],
    }
    append = {
        "inputs": {"ceiling_k": port("TemperatureCeiling", "K")},
        "process": [{"id": "check", "op": "run", "effect": "pure",
            "driver": {"kind": "python", "source": "check.py", "function": "check",
                       "runtime": sys.executable},
            "inputs": {**{name: {"input": name} for name in ("energy_j", "capacity_j_per_k", "ceiling_k")},
                       "rise_k": {"step": "compute"}}}],
        "claims": [{"id": "ceiling", "relation": "urn:noema:fixture:temperature-at-most",
            "scope": definition["scope"], "expected": "pass", "checks": ["check"],
            "arguments": {"rise": {"step": "compute"}, "ceiling": {"input": "ceiling_k"}}}],
    }
    return definition, append


def sources(values):
    return {name: {"source": SOURCE + "/" + name} for name in values}


def changed_fields(before, after, pointer=""):
    if isinstance(before, dict) and isinstance(after, dict):
        return [path for name in sorted(before.keys() | after.keys()) for path in (
            changed_fields(before[name], after[name], pointer + "/" + name)
            if name in before and name in after else [pointer + "/" + name])]
    if isinstance(before, list) and isinstance(after, list) and len(before) == len(after):
        return [path for index, (left, right) in enumerate(zip(before, after, strict=True))
                for path in changed_fields(left, right, pointer + "/" + str(index))]
    return [] if before == after else [pointer or "/"]


def _write_scripts(directory):
    directory.mkdir(parents=True, exist_ok=True)
    for name, source in SCRIPTS.items():
        (directory / name).write_text(source, encoding="utf-8")


class DirectBaseline:
    """Persistent content-keyed memoization for the same supplied programs."""

    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        path = self.directory / "cache.json"
        self.cache = json.loads(path.read_bytes()) if path.exists() else {}

    def call(self, source, function, inputs, provenance):
        raw = source.encode()
        key = digest({"program": digest(raw), "function": function, "inputs": inputs,
                      "sources": provenance, "runtime": digest(Path(sys.executable).read_bytes())})
        if key in self.cache:
            return self.cache[key], key, True
        program = self.directory / (digest(raw)[7:] + ".py")
        program.write_bytes(raw)
        process = subprocess.run([sys.executable, "-B", "-c", WORKER, str(program), function,
                                  json.dumps(inputs)], capture_output=True, text=True, check=True)
        value = json.loads(process.stdout)
        self.cache[key] = value
        (self.directory / "cache.json").write_bytes(canonical(self.cache))
        return value, key, False

    def execute(self, values, *, checked, method="rise"):
        started = time.perf_counter()
        used = {name: values[name] for name in ("energy_j", "capacity_j_per_k")}
        result, origin, reused = self.call(COMPUTE, method, used, sources(used))
        calls, reuse = int(not reused), int(reused)
        accepted = None
        if checked:
            tested = {**values, "rise_k": result}
            provenance = {**sources(values), "rise_k": {"derived_from": origin}}
            accepted, _, reused = self.call(CHECK, "check", tested, provenance)
            calls += int(not reused)
            reuse += int(reused)
        return {"outputs": {"rise_k": result}, "accepted": accepted,
                "new_calls": calls, "reused_calls": reuse,
                "elapsed_s": time.perf_counter() - started}


def _review(project, result):
    reviewed = api.inspect(str(project), run=result["run"], current=True)["current"]
    if not reviewed["integrity"]["ok"] or reviewed["reexecuted"] or reviewed["changes"]:
        raise AssertionError(reviewed)
    return reviewed["integrity"]


def _row(label, result, definition, elapsed, baseline, adaptation):
    if result["status"] != "completed":
        raise AssertionError(result)
    accepted = result["acceptance"]["accepted"]
    if result["outputs"] != baseline["outputs"] or accepted is not baseline["accepted"]:
        raise AssertionError({"core": result, "baseline": baseline})
    return {"stage": label, "run": result["run"], "revision": result["revision"],
            "record": result["record"], "declared_steps": len(definition["process"]),
            "declared_claims": len(definition["claims"]), "definition_bytes": len(canonical(definition)),
            "definition_digest": digest(definition), "declaration_field_changes": len(adaptation),
            "changed_declarations": adaptation, "outputs": result["outputs"], "accepted": accepted,
            "new_calls": len(result["work"]), "reused_calls": len(result["reused"]),
            "work": result["work"], "reused": result["reused"], "elapsed_s": elapsed,
            "baseline": baseline}


def _code_cost():
    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
    functions = [node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]
    baseline_class = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                          and node.name == "DirectBaseline")
    return {"tool_source_bytes": Path(__file__).stat().st_size,
            "external_wrapper_functions": len(functions),
            "external_wrapper_function_names": sorted(node.name for node in functions),
            "baseline_wrapper_functions": sum(isinstance(node, ast.FunctionDef) for node in baseline_class.body),
            "baseline_worker_bytes": len(WORKER.encode()),
            "reopen_worker_bytes": len(REOPEN.encode()),
            "scientific_script_bytes_per_path": sum(len(value.encode()) for value in SCRIPTS.values()),
            "scientific_functions_per_path": sum(sum(isinstance(node, ast.FunctionDef)
                for node in ast.walk(ast.parse(value))) for value in SCRIPTS.values()),
            "human_authoring_seconds": None,
            "limitations": ["Generated declaration size and executed setup time are measured. Human authoring time is unmeasured.",
                           "The direct baseline provides memoization and identical source programs. It has no claim ledger or independent evidence recheck.",
                           "Worker, runtime probing, recording and transfer overhead differ. Timing is descriptive."]}


def audit(destination):
    destination = Path(destination).resolve()
    if destination.exists() and any(destination.iterdir()):
        raise ValueError("Lifecycle output directory must be empty")
    destination.mkdir(parents=True, exist_ok=True)
    setup = time.perf_counter()
    project, target = destination / "project", destination / "receiver"
    _write_scripts(project)
    target.mkdir()
    baseline_dir = destination / "direct"
    started = time.perf_counter()
    baseline = DirectBaseline(baseline_dir)
    baseline_setup_elapsed = time.perf_counter() - started
    started = time.perf_counter()
    definition, append = fixture()
    declaration_elapsed = time.perf_counter() - started
    initial_definition = deepcopy(definition)
    inputs = {"energy_j": 120, "capacity_j_per_k": 30}
    initial_inputs = deepcopy(inputs)
    started = time.perf_counter()
    api.open_project(str(project))
    configuration_elapsed = time.perf_counter() - started
    rows, reviews, api_calls, previous_inputs = [], [], 1, {}
    setup_elapsed = time.perf_counter() - setup

    def execute(label, parameters, *, previous_definition=None, checked=True, method="rise"):
        nonlocal api_calls, previous_inputs
        started = time.perf_counter()
        result = api.advance(str(project), request=label, detail=True, **parameters)
        elapsed = time.perf_counter() - started
        direct = baseline.execute(inputs, checked=checked, method=method)
        before = previous_definition if previous_definition is not None else definition
        row = _row(label, result, definition, elapsed, direct, changed_fields(before, definition))
        row["changed_inputs"] = changed_fields(previous_inputs, inputs)
        row["input_bytes"] = len(canonical(inputs))
        previous_inputs = deepcopy(inputs)
        row["integrity"] = _review(project, result)
        rows.append(row)
        api_calls += 2
        return result

    first = execute("first-work", {"definition": definition, "inputs": inputs,
                                  "sources": sources(inputs)}, checked=False)
    inspected = api.inspect(str(project), run=first["run"])
    retried = api.advance(str(project), request="first-work", definition=initial_definition,
                          inputs=initial_inputs, sources=sources(initial_inputs), detail=True)
    if retried != first or api.inspect(str(project), run=first["run"]) != inspected:
        raise AssertionError("Same-request replay altered the original execution")
    api_calls += 3
    previous = deepcopy(definition)
    definition["inputs"].update(append["inputs"])
    definition["process"].extend(append["process"])
    definition["claims"].extend(append["claims"])
    inputs["ceiling_k"] = 5
    checked = execute("append-check", {"action": "revise", "base": first["run"],
        "change": {"append": append, "inputs": {"ceiling_k": 5}},
        "sources": sources({"ceiling_k": 5})}, previous_definition=previous)
    inputs["ceiling_k"] = 3
    criterion = execute("criterion-change", {"action": "revise", "base": checked["run"],
                                             "change": {"ceiling_k": 3}})
    inputs["energy_j"] = 60
    changed = execute("input-change", {"action": "revise", "base": criterion["run"],
                                        "change": {"energy_j": 60}})
    previous = deepcopy(definition)
    definition["process"][0]["driver"]["function"] = "alternate"
    method = execute("method-change", {"action": "revise", "base": changed["run"],
                                        "definition": definition}, previous_definition=previous, method="alternate")
    # Both paths retain fixed source copies and caches when the original files disappear.
    for name in SCRIPTS:
        (project / name).unlink()
    started = time.perf_counter()
    process = subprocess.run([sys.executable, "-B", "-c", REOPEN, str(project), method["run"]],
                             capture_output=True, text=True, check=True)
    reopened = json.loads(process.stdout)
    elapsed = time.perf_counter() - started
    baseline = DirectBaseline(baseline_dir)
    row = _row("reopen", reopened["result"], definition, elapsed,
               baseline.execute(inputs, checked=True, method="alternate"), [])
    row["integrity"] = reopened["current"]["integrity"]
    row["changed_inputs"] = []
    row["input_bytes"] = len(canonical(inputs))
    if not row["integrity"]["ok"] or reopened["current"]["reexecuted"]:
        raise AssertionError(reopened)
    rows.append(row)
    api_calls += 3
    reviewed = _review(project, first)
    reviews.append({"run": first["run"], "integrity": reviewed,
                    "then_accepted": api.inspect(str(project), run=first["run"])["run"]["detail"]["acceptance"]["accepted"]})
    api_calls += 2

    started = time.perf_counter()
    draft = api.operate(str(project), operation="extract", arguments={
        "run": reopened["result"]["run"], "invocation": "root", "open_inputs": list(inputs),
        "destination": str(destination / "extracted")})
    described = api.inspect(str(project), component=draft["directory"])
    if described["definition"] != draft["definition"] or described["component"]["revision"] != draft["revision"]:
        raise AssertionError(described)
    extraction_elapsed = time.perf_counter() - started
    started = time.perf_counter()
    api.operate(str(project), operation="export_bundle", arguments={
        "items": [draft["directory"]], "destination": str(destination / "bundle")})
    api.open_project(str(target))
    imported = api.operate(str(target), operation="import_bundle", arguments={"bundle": str(destination / "bundle")})
    transfer_elapsed = time.perf_counter() - started
    if imported["active_evidence"]:
        raise AssertionError("A method transfer activated old evidence")
    api_calls += 5
    reference = {"id": draft["id"], "revision": draft["revision"]}
    inputs = {"energy_j": 90, "capacity_j_per_k": 30, "ceiling_k": 2}
    started = time.perf_counter()
    transferred = api.advance(str(target), request="crossproject", component=reference,
                              inputs=inputs, sources=sources(inputs), libraries=[imported["library"]], detail=True)
    elapsed = time.perf_counter() - started
    baseline = DirectBaseline(destination / "direct-receiver")
    row = _row("crossproject-new-inputs", transferred, draft["definition"], elapsed,
               baseline.execute(inputs, checked=True, method="alternate"), [])
    row["changed_inputs"] = changed_fields(previous_inputs, inputs)
    row["input_bytes"] = len(canonical(inputs))
    row["integrity"] = _review(target, transferred)
    rows.append(row)
    api_calls += 2
    required = [(1, 0), (1, 1), (1, 1), (2, 0), (2, 0), (0, 2), (2, 0)]
    if [(row["new_calls"], row["reused_calls"]) for row in rows] != required:
        raise AssertionError(rows)
    report = {"format": "noema.core-lifecycle/1", "passed": True, "model_calls": 0,
        "fixture": {"local_only": True, "scope": definition["scope"],
                    "scripts": {name: digest(value.encode()) for name, value in SCRIPTS.items()}},
        "stages": rows, "old_records": reviews,
        "extraction": {**{name: draft[name] for name in ("id", "revision", "open_inputs", "published", "activated")},
                       "invocation": "root", "elapsed_s": extraction_elapsed,
                       "definition_bytes": len(canonical(draft["definition"])),
                       "declared_steps": len(draft["definition"]["process"]),
                       "new_calls": 0, "reused_calls": 0},
        "transfer": {"active_evidence": imported["active_evidence"], "elapsed_s": transfer_elapsed,
                     "new_project_reused_calls": len(transferred["reused"])},
        "costs": {**_code_cost(), "setup_elapsed_s": setup_elapsed,
                  "core_configuration_elapsed_s": configuration_elapsed,
                  "baseline_configuration_elapsed_s": baseline_setup_elapsed,
                  "declaration_generation_elapsed_s": declaration_elapsed,
                  "public_api_calls": api_calls, "reopen_processes": 1,
                  "baseline_requests": len(rows),
                  "baseline_cache_policy": "Persistent program, inputs, explicit source identity and runtime digest keys. Empty receiver cache.",
                  "core_new_calls": sum(row["new_calls"] for row in rows),
                  "core_reused_calls": sum(row["reused_calls"] for row in rows),
                  "direct_new_calls": sum(row["baseline"]["new_calls"] for row in rows),
                  "direct_reused_calls": sum(row["baseline"]["reused_calls"] for row in rows)}}
    (destination / "audit.json").write_bytes(canonical(report))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    arguments = parser.parse_args()
    result = audit(arguments.destination)
    print(json.dumps({"passed": result["passed"], "stages": len(result["stages"]),
                      "costs": result["costs"]}, sort_keys=True))


if __name__ == "__main__":
    main()
