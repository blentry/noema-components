"""Exercise composition over MCP and verify the delivered products after shutdown."""

import argparse
import asyncio
import base64
import json
import math
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent / "campaign"))
from catalog import digest, load, write
from declaration import Revision
from qualify import connect, require

BALANCE = "longitudinal-balance"
BUILDER = "python-offline-product"
LOOP = "boptest-building-energy-closed-loop"
POLICIES = ("heat-pump-control-policy", "heat-pump-threshold-policy")
MASSES = {"mass_kg": 1000, "rotating_mass_kg": 100}
BUILD = {
    "filename": "wheel.pyz",
    "probe": {
        "acceleration_mps2": 1,
        "resistance_N": 50,
        "projection": 0.01,
        "distance_m": 10,
    },
}


async def register(call, catalog, root):
    """Use project-only registration for draft acceptance. Never admit to a library."""
    uploaded = set()
    for key, study in catalog.items():
        revision = Revision(study, catalog, root / "fixtures" / key)
        document = revision.document()
        for ref, path in revision.files.items():
            if ref not in uploaded:
                require((await call("blob", file=str(path)))["ref"] == "urn:noema:blob:" + ref, path)
                uploaded.add(ref)
        receipt = await call("publish", kind="knowledge", document=document)
        require(receipt["graph"] == study.graph, receipt)


async def material(call, study, target):
    cards = (await call("discover", output=study.output))["candidates"]
    (card,) = (item for item in cards if item["graph"] == study.graph)
    (offer,) = card["delivery"]
    result = await call(
        "deliver", graph=study.graph, implementation=offer["implementation"], directory=str(target)
    )
    require(all(result[key] == value for key, value in offer.items()), result)
    for name, ref in result["files"].items():
        require(digest((target / name).read_bytes()) == ref, name)
    return result


async def propose(call, base, scope, target, inputs):
    goal = base + "/goal"
    draft = await call("draft-goal", goal=goal, requires=[target], available=inputs)
    require(not draft["missing_values"], draft)
    await call("publish", kind="goal", document=draft["document"])
    options = {"goal": goal, "knowledge_graphs": scope, "max_calls": 2}
    proposal = await call("propose", **options)
    return options, draft["inputs"], proposal


async def check_variant(call, options, values, proposal, path):
    expected = [s.graph for s in path]
    choices = [c for c in proposal["candidates"] if [x["graph"] for x in c["calls"]] == expected]
    require(
        proposal["status"] == "proposed" and len(choices) == 1,
        (expected, proposal.get("near_matches"), [c["calls"] for c in proposal["candidates"]]),
    )
    candidate = choices[0]["calls"]
    plan = await call("check-plan", **options, candidate=candidate)
    require(plan["status"] == "ready" and not plan.get("unverified"), plan)
    return values, path[-1].output, {
        "goal": options["goal"],
        "proposal": proposal["proposal_graph"],
        "calls": candidate,
        "plan": plan["plan_graph"],
        "execution": options["goal"] + "/run/" + path[0].key,
    }


async def execute(call, values, output, record):
    run = await call("run", plan=record["plan"], execution=record["execution"], inputs=values)
    require(
        run["status"] == "completed" and run.get("accepted") is True,
        {key: value for key, value in run.items() if key != "data"},
    )
    return run["data"][output], {**record, "judgment": run["judgment"]}


async def longitudinal(call, base, catalog, root):
    solver, builder = catalog[BALANCE], catalog[BUILDER]
    scope = [s.graph for s in load([BALANCE, BUILDER]).values()]
    build = {"concept": builder.input, "value": BUILD}
    varying = {
        "concept": solver.input,
        "value": dict(MASSES, mass_flow_kg_s=4),
        "protocol": "continuous-mass-flow",
    }
    options, _, blocked = await propose(
        call, base + "/variable", scope, builder.output, [varying, build]
    )
    require(
        blocked["status"] == "blocked" and not blocked["candidates"],
        ("Continuous mass was accepted as constant mass", blocked),
    )
    bad = [{"graph": s.graph, "component": s.component} for s in (solver, builder)]
    refused = await call("check-plan", **options, candidate=bad)
    require(
        refused["status"] == "blocked"
        and any(
            gap["reason"] == "interface_mismatch"
            and gap.get("graph") == solver.graph
            and any(
                "constant-mass" in mismatch["detail"]
                and "continuous-mass-flow" in mismatch["detail"]
                for mismatch in gap["mismatches"]
            )
            for gap in refused["near_matches"]
        ),
        refused,
    )
    fixed = {"concept": solver.input, "value": MASSES, "protocol": "constant-mass"}
    route = await propose(call, base + "/fixed", scope, builder.output, [fixed, build])
    variant = await check_variant(call, *route, [solver, builder])
    report, record = await execute(call, *variant)
    product = report["value"]
    tree = await material(call, solver, root / "solver")
    archive = base64.b64decode(product["archive_base64"], validate=True)
    require(digest(archive) == product["digest"], "Archive digest mismatch")
    observed = product["observed"]
    require(
        math.isclose(observed["wheel_force_N"], 1248.0665)
        and math.isclose(observed["positive_work_J"], 12480.665)
        and observed["used"]["methods"] == ["wheel_force", "wheel_work"],
        observed,
    )
    require(product["manifest"]["origin"] == tree["implementation"], product["manifest"])
    (root / BUILD["filename"]).write_bytes(archive)
    record.update(
        archive=product["digest"],
        manifest=product["manifest"],
        observed=observed,
        source_graph_digest=tree["graph_digest"],
        build=BUILD,
        masses=MASSES,
        variable_mass={
            "goal": options["goal"],
            "proposal": blocked["proposal_graph"],
            "status": refused["status"],
            "reason": refused["near_matches"],
        },
    )
    return record


async def feedback(call, base, catalog, root):
    loop = catalog[LOOP]
    scope = [s.graph for s in load([LOOP]).values()]
    tree = await material(call, loop, root / "loop")
    inputs = [
        {"concept": loop.input, "value": loop.cases[0]["request"]},
        {
            "concept": catalog[POLICIES[0]].input,
            "value": {
                "samples": [{"time_s": 0, "predicted_zone_temperature_c": 18.0, "occupied": True}]
            },
        },
    ]
    route = await propose(call, base + "/loop", scope, loop.output, inputs)
    # Check both against the same history before either policy creates a reusable output.
    variants = {key: await check_variant(call, *route, [catalog[key], loop]) for key in POLICIES}
    records = {}
    for key, case in zip(POLICIES, loop.cases, strict=True):
        report, record = await execute(call, *variants[key])
        result = report["value"]
        selection = result["used_policy"]
        require(selection == case["inputs"]["policy"] == report["inputs"]["policy"], selection)
        require(selection["digest"] == tree["files"][key + "/run.py"], selection)
        require([s["policy_calls"] for s in result["scenarios"]] == [0, 96, 96], selection)
        require(
            next(s for s in result["scenarios"] if s["scenario"] == "clock_fault")["metrics"][
                "rejected_sensor_samples"
            ]
            == 56,
            selection,
        )
        judgment = await call("assess", case=loop.case_id(case), graphs=scope)
        require(
            judgment["status"] == "passed"
            and judgment["positive"] is True
            and judgment["component_graph"] == loop.graph
            and judgment["scope"] == loop.case_id(case) + "/scope",
            judgment,
        )
        require(result["controller"] == case["expected"]["controller"], selection)
        for scenario in result["scenarios"]:
            expected = case["expected"]["scenarios"][scenario["scenario"]]
            require(
                all(
                    math.isclose(
                        scenario["metrics"][k], v, rel_tol=case["rtol"], abs_tol=case["atol"]
                    )
                    for k, v in expected.items()
                ),
                scenario["metrics"],
            )
        write(root / f"{key}.json", report)
        record.update(
            used=selection,
            case=loop.case_id(case),
            assessment=judgment,
            source_graph_digest=tree["graph_digest"],
            report_digest=digest((root / f"{key}.json").read_bytes()),
            feedback_kwh=result["scenarios"][1]["metrics"]["electricity_kwh"],
        )
        records[key] = record
    for key in ("scope", "execution", "assessment_graph"):
        require(len({r["assessment"][key] for r in records.values()}) == 2, f"Reused {key}")
    require(len({r["feedback_kwh"] for r in records.values()}) == 2, "Policy had no effect")
    return records


def verify_program(root, record):
    content = (root / BUILD["filename"]).read_bytes()
    with TemporaryDirectory() as temp:
        path = Path(temp) / "offline.pyz"
        path.write_bytes(content)
        require(digest(content) == record["archive"], "Detached file differs from the build")
        with ZipFile(path) as package:
            require(
                json.loads(package.read("manifest.json")) == record["manifest"], "Manifest mismatch"
            )
            for key in ("__main__.py", "balance.py", "LICENSE"):
                source = root / "solver" / BALANCE
                original = source / key if key == "LICENSE" else source / "resources" / key
                require(package.read(key) == original.read_bytes(), f"Adapted source: {key}")
        cmd = ["/usr/bin/python3", "-I", "-S", "-B", path]
        probe = {"wheel_force_N": -1050, "resistance_N": 50, "projection": 0, "distance_m": 5}
        trial = subprocess.run(
            cmd,
            env={},
            cwd=temp,
            input=json.dumps(probe),
            capture_output=True,
            text=True,
            check=True,
            timeout=15,
        )
        result = json.loads(trial.stdout)
        require(
            (result["work_J"], result["positive_work_J"], result["acceleration_mps2"])
            == (-5250, 0, -1),
            result,
        )
        require(result["used"]["methods"] == ["acceleration", "wheel_work"], result)
        for key in ("balance.py", "model.json"):
            require(
                result["used"][key]
                == record["manifest"]["digests"][key]
                == record["observed"]["used"][key],
                key,
            )
        rejected = subprocess.run(
            cmd,
            check=False,
            env={},
            cwd=temp,
            input=json.dumps(dict(probe, mass_flow_kg_s=4)),
            capture_output=True,
            text=True,
            timeout=15,
        )
        require(
            rejected.returncode and "fixed-mass" in rejected.stderr, "Expected mass-flow rejection"
        )
        record["standalone"] = {"input": probe, "output": result, "mass_flow_rejected": True}


def verify_feedback(root, records):
    runtime = Path(os.environ.get("NOEMA_RUNTIME", Path.home() / ".local/share/noema/runtime"))
    python = runtime / "env/building/bin/python"
    tree = root / "loop"
    manifest = json.loads((tree / "manifest.json").read_bytes())
    probe = """
import importlib.metadata, json, runpy, sys
env = json.load(open('manifest.json'))['environment']
assert sys.version.split()[0] == env['python']
assert all(importlib.metadata.version(k) == v for k, v in env['packages'].items())
answer = runpy.run_path(sys.argv[1])[sys.argv[2]](json.load(sys.stdin), {})
assert 'noema' not in sys.modules
json.dump(answer['result'], sys.stdout, allow_nan=False)
"""
    for key, record in records.items():
        report = json.loads((root / f"{key}.json").read_bytes())
        trial = subprocess.run(
            [python, "-I", "-B", "-c", probe, tree / manifest["entry"], manifest["function"]],
            cwd=tree,
            env={},
            input=json.dumps({"request": report["request"], "policy": record["used"]}),
            capture_output=True,
            text=True,
            check=True,
            timeout=180,
        )
        require(json.loads(trial.stdout) == report["value"], "Standalone loop differs: " + key)
        record["standalone"] = {
            "same_trajectory": True,
            "policy_calls": [s["policy_calls"] for s in report["value"]["scenarios"]],
        }


async def main(root, library):
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise ValueError("Use an empty engineering directory")
    catalog = load([BALANCE, BUILDER, LOOP])
    async with connect(root, library or root / ".noema/library", root / ".noema/store") as call:
        project = await call("open-project")
        base = project["project_id"] + "/products"
        note = Path(project["tasks_dir"]) / "products.md"
        note.write_text(
            "# Offline program and replaceable control\n\nConstant mass only. Fixed BOPTEST simulation.\n"
        )
        if library is None:
            await register(call, catalog, root)
        program = await longitudinal(call, base, catalog, root)
        print("Built and checked constant-mass product; continuous flow blocked.", flush=True)
        feedback_runs = await feedback(call, base, catalog, root)
    verify_program(root, program)
    verify_feedback(root, feedback_runs)
    write(root / "acceptance.json", {"program": program, "feedback": feedback_runs})
    with note.open("a") as stream:
        stream.write(
            "\nSee acceptance.json, solver/manifest.json, loop/manifest.json and wheel.pyz.\n"
        )
        for row in (program, *feedback_runs.values()):
            stream.write(f"\n- {row['goal']} : {row['plan']} : {row['execution']}\n")
    print("Verified both detached products:", root / "acceptance.json", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--library", type=Path, help="Use an existing copy instead of local drafts")
    args = parser.parse_args()
    asyncio.run(main(args.project.resolve(), args.library.resolve() if args.library else None))
