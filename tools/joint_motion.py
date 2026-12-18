#!/usr/bin/python3
"""Exercise one project-local joint motion calculation and its member checks."""

from __future__ import annotations

import argparse
import inspect
import json
import math
import shutil
import subprocess
from copy import deepcopy
from pathlib import Path

from noema import api, compiler, components, coverage
from noema.ledger import Ledger
from noema.model import FORMAT, canonical, digest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "authoring/motion/transfer"
TRANSITION = "urn:noema:component:held-linear-transition"
PROPAGATOR = "urn:motion:project:sequence-propagation"
JOINT = "urn:motion:project:held-sequence"
REPORT = {"step": "joint", "pointer": "/report"}
TRAJECTORY = {"step": "joint", "pointer": "/trajectory"}
REQUEST = {"input": "request"}
SEQUENCE = {"input": "sequence"}


def require(condition, detail):
    if not condition:
        raise AssertionError(detail)


def pin(component):
    return {"id": component.id, "revision": component.revision}


def contract(port):
    return {key: deepcopy(value) for key, value in port.items() if key != "binding"}


def propagation(transition, study):
    steps = {step["id"]: deepcopy(step) for step in study.definition["process"]}
    sequence = deepcopy(study.inputs["sequence"])
    trajectory = deepcopy(study.outputs["trajectory"])
    calculate, check = steps["propagate"], steps["sequence-check"]
    calculate["inputs"]["report"] = check["inputs"]["report"] = {"input": "report"}
    return {
        "format": FORMAT,
        "id": PROPAGATOR,
        "version": "1.0.0",
        "title": "Propagate named inputs over a held transition",
        "scope": "Fixed sample period, state order, channel units and zero-order hold.",
        "inputs": {
            "report": contract(transition.outputs["report"]),
            "sequence": sequence,
        },
        "outputs": {"trajectory": trajectory},
        "process": [calculate, check],
        "claims": [
            {
                "id": "sequence",
                "checks": [check["id"]],
                "arguments": deepcopy(check["inputs"]),
            }
        ],
    }


def joint(transition, propagator, study):
    """Bind both original check programs to the fields of a single action."""
    original = {step["id"]: step for step in transition.definition["process"]}
    check_transition = deepcopy(original["invariant"])
    check_transition.update(
        id="column-check", inputs={"request": REQUEST, "report": REPORT}
    )
    check_sequence = deepcopy(propagator.definition["process"][1])
    check_sequence["inputs"] = {
        "report": REPORT,
        "sequence": SEQUENCE,
        "trajectory": TRAJECTORY,
    }
    whole = deepcopy(
        next(
            step for step in study.definition["process"] if step["id"] == "whole-check"
        )
    )
    whole["inputs"] = {
        "request": REQUEST,
        "sequence": SEQUENCE,
        "trajectory": TRAJECTORY,
    }
    env = transition.definition["delivery"]["transition"]["environment"]
    program = {
        "kind": "python",
        "source": "joint.py",
        "function": "run",
        "runtime": original["solve"]["driver"]["runtime"],
        "python_version": env["python"],
        "packages": env["packages"],
        "parameters": {
            "scope": check_transition["driver"]["parameters"]["scope"],
            "environment": env,
        },
        "modules": {"transition.py": "transition.py", "propagate.py": "propagate.py"},
    }
    calculate = {
        "id": "joint",
        "op": "run",
        "effect": "pure",
        "driver": program,
        "inputs": {"request": REQUEST, "sequence": SEQUENCE},
        "outputs": {
            "report": contract(transition.outputs["report"]),
            "trajectory": contract(propagator.outputs["trajectory"]),
        },
    }
    return {
        "format": FORMAT,
        "id": JOINT,
        "version": "1.0.0",
        "title": "Joint held transition and trajectory",
        "scope": "One finite input sequence. Original column and recurrence checks plus RK4 integration.",
        "inputs": {
            "request": transition.inputs["request"],
            "sequence": propagator.inputs["sequence"],
        },
        "outputs": {
            "trajectory": {
                **contract(propagator.outputs["trajectory"]),
                "binding": TRAJECTORY,
            }
        },
        "process": [calculate, check_transition, check_sequence, whole],
        "claims": [
            {
                "id": "columns",
                "checks": ["column-check"],
                "expected": "pass",
                "arguments": {
                    "request": REQUEST,
                    "result": {"step": "joint", "pointer": "/report/value"},
                },
            },
            {
                "id": "sequence",
                "checks": ["sequence-check"],
                "arguments": check_sequence["inputs"],
            },
            {
                "id": "continuous",
                "checks": ["whole-check"],
                "arguments": whole["inputs"],
            },
        ],
        "coverage": [
            {
                "component": transition.id,
                "revision": transition.revision,
                "inputs": {"request": REQUEST},
                "outputs": {"report": REPORT},
                "checks": ["column-check"],
                "claims": ["columns"],
            },
            {
                "component": propagator.id,
                "revision": propagator.revision,
                "inputs": {"report": REPORT, "sequence": SEQUENCE},
                "outputs": {"trajectory": TRAJECTORY},
                "checks": ["sequence-check"],
                "claims": ["sequence"],
            },
        ],
    }


def publish(project, definition, folder):
    document = folder / "component.json"
    document.write_bytes(canonical(definition))
    api.operate(
        str(project),
        operation="publish",
        arguments={
            "component": str(document),
            "library": str(project / "library"),
        },
    )
    return components.resolve(pin(components.load(document)), [project / "library"])


def prepare(project, library, python):
    project, library = Path(project).resolve(), Path(library).resolve()
    if project == library or project.is_relative_to(library):
        raise ValueError(
            "Use a separate engineering directory for project-local components"
        )
    project.mkdir(parents=True, exist_ok=True)
    local = project / "library"
    api.open_project(str(project), libraries=[str(library)], workspace=str(project))
    api.operate(
        str(project),
        operation="configure_runtime",
        arguments={
            "profile": "mechanics",
            "python": str(python),
        },
    )
    transition = components.resolve(TRANSITION, [library])
    study = components.resolve("urn:noema:study:held-sequence", [library])
    require(
        study.definition["dependencies"]["transition"] == pin(transition),
        "Different transition revision",
    )
    delivery = api.operate(
        str(project),
        operation="deliver",
        arguments={
            "component": pin(transition),
            "group": "transition",
            "destination": str(project / "delivery"),
        },
    )
    (group,) = delivery["groups"]
    for name, expected in delivery["files"].items():
        require(digest((project / "delivery" / name).read_bytes()) == expected, name)
    folder = project / "declarations/propagation"
    folder.mkdir(parents=True, exist_ok=True)
    for name in ("propagate.py", "check_sequence.py", "check_joint.py"):
        require(digest((EXAMPLE / name).read_bytes()) == study.assets[name], name)
        if name != "check_joint.py":
            shutil.copyfile(EXAMPLE / name, folder / name)
    member = publish(project, propagation(transition, study), folder)
    folder = project / "declarations/joint"
    folder.mkdir(parents=True, exist_ok=True)
    for name in ("joint.py", "check_joint.py"):
        shutil.copyfile(EXAMPLE / name, folder / name)
    for name in ("propagate.py", "check_sequence.py"):
        shutil.copyfile(Path(member.directory) / name, folder / name)
    shutil.copyfile(project / "delivery" / group["entry"], folder / "transition.py")
    for name in ("_drivers/invariant.py", "check.py"):
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(transition.directory) / name, folder / name)
    definition = joint(transition, member, study)
    libraries = [str(local), str(library)]
    compiler.compile_component(definition, libraries, directory=folder)
    implementation = publish(project, definition, folder)
    api.open_project(str(project), libraries=libraries)
    return transition, member, implementation, delivery


def execute(project, implementation, inputs, request, *, document=None):
    """Invoke the joint component explicitly and retain its actual execution frame."""
    root = {
        "format": FORMAT,
        "id": "urn:motion:project:trial",
        "version": "1.0.0",
        "title": "Held-input rotor trial",
        "scope": implementation.definition["scope"],
        "dependencies": {"joint": str(document) if document else pin(implementation)},
        "inputs": implementation.inputs,
        "outputs": {
            "trajectory": {
                **contract(implementation.outputs["trajectory"]),
                "binding": {"step": "trial", "pointer": "/trajectory"},
            }
        },
        "process": [
            {
                "id": "trial",
                "op": "call",
                "component": "joint",
                "effect": "pure",
                "inputs": {"request": REQUEST, "sequence": SEQUENCE},
            }
        ],
    }
    result = api.advance(str(project), request=request, definition=root, inputs=inputs, detail=True)
    ledger = Ledger(project, project)
    frame = ledger.frames(result["run"]).get("root/trial", {})
    events = ledger.events(result["run"])
    return result, frame, events


def screened_periods(delivery, problem):
    """Run in an isolated interpreter with the delivered files and the original trial."""
    import json
    import sys
    from hashlib import sha256
    from importlib.metadata import version
    from pathlib import Path
    from runpy import run_path

    folder = Path(delivery)
    manifest = json.loads((folder / "delivery.json").read_bytes())
    (group,) = manifest["groups"]
    for filename, expected in manifest["files"].items():
        if "sha256:" + sha256((folder / filename).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Changed delivery file {filename}")
    env = group["environment"]
    if sys.version.split()[0] != env["python"] or any(
        version(k) != v for k, v in env["packages"].items()
    ):
        raise ValueError("Different numerical environment")
    transition = run_path(str(folder / group["entry"]))[group["function"]]
    checker = "held-linear-transition/check.py"
    check = run_path(str(folder / checker))["check"]
    trial = run_path("screen.py")["trial"]
    rows = [
        trial(
            {**problem["model"], "dt_s": period}, problem["screen"], transition, check
        )
        for period in problem["screen"]["periods_s"]
    ]
    return {
        "source": manifest["files"][group["entry"]],
        "checker": manifest["files"][checker],
        "trials": rows,
        "selected": max(row["model"]["dt_s"] for row in rows if row["passed"]),
    }


def screen(project, python, problem):
    folder = project / "screen"
    folder.mkdir(exist_ok=True)
    shutil.copyfile(EXAMPLE / "screen.py", folder / "screen.py")
    script = inspect.getsource(screened_periods) + (
        "\nimport json,sys\njson.dump(screened_periods(sys.argv[1],json.load(sys.stdin)),sys.stdout,allow_nan=False)\n"
    )
    trial = subprocess.run(
        [str(python), "-I", "-B", "-c", script, str(project / "delivery")],
        input=canonical(problem),
        cwd=folder,
        env={},
        capture_output=True,
        timeout=60,
        check=True,
    )
    result = json.loads(trial.stdout)
    require(
        [(row["model"]["dt_s"], row["passed"]) for row in result["trials"]]
        == [(0.05, True), (0.1, True), (0.2, True), (0.4, False)],
        result,
    )
    require(result["selected"] == problem["model"]["dt_s"] == 0.2, result)
    rejected = result["trials"][-1]
    require(
        rejected["peak_rad_s"] > problem["screen"]["max_speed_rad_s"]
        and rejected["error_rad_s"] > problem["screen"]["max_error_rad_s"],
        rejected,
    )
    (folder / "screening.json").write_bytes(canonical(result))
    return result


def verify_rotor(inputs, trajectory):
    sequence = inputs["sequence"]
    h = sequence["dt_s"]
    k = -math.expm1(-h)
    angle, speed = sequence["initial"]
    states = trajectory["states"]
    require(states[0] == sequence["initial"], "Wrong initial state")
    for sample, (position, velocity) in zip(
        sequence["samples"], states[1:], strict=True
    ):
        target = 2 * sample["current"] - sample["load"]
        angle += k * speed + (h - k) * target
        speed += k * (target - speed)
        require(
            math.isclose(angle, position, abs_tol=2e-11)
            and math.isclose(speed, velocity, abs_tol=2e-11),
            (position, velocity),
        )


def audit(implementation, members, execution, *, swapped=False):
    """Verify values, digests, sources and program identities against original events."""
    result, frame, events = execution
    require(not result["reused"], "A prior event was substituted for a trial action")
    invocations = [event for event in events if event["kind"] == "invocation_started"]
    require(len(invocations) == 1, "Expected a single joint invocation")
    (invocation,) = invocations
    require(
        invocation["detail"]["component"] == implementation.id
        and invocation["detail"]["revision"] == implementation.revision,
        invocation,
    )
    actions = {
        event["id"]: event["detail"]
        for event in events
        if event["kind"] == "action_started"
    }
    outcomes = {
        event["detail"]["event"]: event["detail"]
        for event in events
        if event["kind"] == "action_completed"
    }
    observations = {row["step"]: row for row in frame["observations"]}
    require(
        len(actions) == len(outcomes) == len(observations) == 4,
        "Expected one action and three checks",
    )
    require(
        set(observations) == {"joint", "column-check", "sequence-check", "whole-check"},
        observations,
    )
    for step in implementation.definition["process"]:
        name = step["id"]
        observation = observations[name]
        event = observation["event"]
        require(observation["invocation"] == invocation["detail"]["path"], name)
        require(actions[event]["path"] == "root/trial/" + name, name)
        require(actions[event]["driver"] == step["driver"], name)
        require(actions[event]["input_digest"] == digest(observation["values"]), name)
        require(outcomes[event]["output_digest"] == digest(observation["result"]), name)
        require(outcomes[event]["value"] == observation["result"], name)
        require(
            observation["program"] == coverage.checker_identity(implementation, step),
            name,
        )
    require(
        len({row["event"] for row in observations.values()}) == 4,
        "Repeated action event",
    )
    calculation = observations["joint"]
    report = calculation["result"]["report"]
    trajectory = calculation["result"]["trajectory"]
    for key, checks in (
        ("report", ("column-check", "sequence-check")),
        ("trajectory", ("sequence-check", "whole-check")),
    ):
        for check in checks:
            require(
                observations[check]["bindings"][key]
                == {
                    "event": calculation["event"],
                    "port": "result",
                    "pointer": "/" + key,
                },
                check,
            )
            require(
                observations[check]["values"][key] == calculation["result"][key], check
            )
    prepared = coverage.prepare(
        members, implementation, implementation.definition["coverage"]
    )
    namespace = {
        "inputs": frame["inputs"],
        "steps": frame["steps"],
        "sources": frame["sources"],
        "environments": frame["environments"],
        "invocation": frame["owner_path"],
    }
    issues = coverage.runtime(prepared, namespace, frame["observations"])
    checks = {key: row["result"] for key, row in observations.items() if key != "joint"}
    require(
        checks
        == {"column-check": not swapped, "sequence-check": True, "whole-check": True},
        checks,
    )
    if swapped:
        require(result["status"] == "failed" and not result.get("outputs"), result)
        require(
            issues
            and issues == result["error"]["issues"]
            and all(
                item.get("check") == "column-check"
                and item.get("component") == TRANSITION
                for item in issues
            ),
            issues,
        )
    else:
        require(
            result["status"] == "completed"
            and result["acceptance"]["accepted"] is True,
            result,
        )
        require(not issues and result["outputs"] == {"trajectory": trajectory}, issues)
        require(
            {item["id"]: item["verdict"] for item in result["judgments"]}
            == {"columns": "pass", "sequence": "pass", "continuous": "pass"},
            result["judgments"],
        )
        for item in result["judgments"]:
            claim = next(
                row
                for row in implementation.definition["claims"]
                if row["id"] == item["id"]
            )
            expected = {observations[name]["event"] for name in claim["checks"]}
            require({proof["event"] for proof in item["evidence"]} == expected, item)
    verify_rotor(calculation["values"], trajectory)
    return {
        "run": result["run"],
        "status": result["status"],
        "record": result["record"],
        "implementation": pin(implementation),
        "invocation": invocation["id"],
        "calculation": calculation["event"],
        "checks": checks,
        "issues": issues,
        "check_events": {name: observations[name]["event"] for name in checks},
        "report_digest": digest(report),
        "trajectory_digest": digest(trajectory),
        "trajectory": trajectory,
        "coverage": prepared,
        "events": events,
        "observations": frame["observations"],
    }


def swapped_columns(request):
    """Fault fixture. Exchange only the two held-input columns before propagation."""
    from original_transition import transition

    value = transition(request)
    columns = value["G"]
    columns["current"], columns["load"] = columns["load"], columns["current"]
    return value


def negative_case(project, library, python, implementation, inputs):
    folder = project / "fault"
    shutil.copytree(Path(implementation.directory), folder)
    definition = deepcopy(implementation.definition)
    driver = definition["process"][0]["driver"]
    driver["modules"].update(
        {"original_transition.py": "transition.py", "transition.py": "swapped.py"}
    )
    (folder / "swapped.py").write_text(
        inspect.getsource(swapped_columns) + "\ntransition = swapped_columns\n"
    )
    document = folder / "component.json"
    document.write_bytes(canonical(definition))
    broken = components.load(document)
    require(
        broken.revision != implementation.revision,
        "Fault fixture must have its own revision",
    )
    trial = project / "negative"
    trial.mkdir()
    api.open_project(
        str(trial),
        libraries=[str(project / "library"), str(library)],
        workspace=str(trial),
    )
    api.operate(
        str(trial),
        operation="configure_runtime",
        arguments={"profile": "mechanics", "python": str(python)},
    )
    return broken, execute(trial, broken, inputs, "swapped-columns", document=document)


def accept(project, library, python):
    project, library, python = (
        Path(project).resolve(),
        Path(library).resolve(),
        Path(python).absolute(),
    )
    if project.exists() and any(project.iterdir()):
        raise ValueError("Use an empty engineering directory")
    problem = json.loads((EXAMPLE / "problem.json").read_bytes())
    inputs = {"request": problem["model"], "sequence": problem["sequence"]}
    transition, member, implementation, delivery = prepare(project, library, python)
    members = [transition, member]
    selection = screen(project, python, problem)
    entry = delivery["groups"][0]["entry"]
    require(
        selection["source"]
        == implementation.assets["transition.py"]
        == delivery["files"][entry],
        entry,
    )
    require(
        selection["checker"] == implementation.assets["check.py"],
        "Transition checker differs",
    )
    single = api.advance(
        str(project),
        request="transition",
        component=pin(transition),
        inputs={"request": problem["model"]},
        detail=True,
    )
    require(
        single["status"] == "completed" and single["acceptance"]["accepted"] is True,
        single,
    )
    checked = single["outputs"]["report"]["value"]
    require(
        checked
        == next(
            row["transition"]
            for row in selection["trials"]
            if row["model"]["dt_s"] == selection["selected"]
        ),
        "Different screened transition",
    )
    actual = execute(project, implementation, inputs, "joint")
    normal = audit(implementation, members, actual)
    review = api.inspect(str(project), run=normal["run"], current=True)["current"]
    require(
        review["integrity"]["ok"]
        and review["integrity"]["verified_steps"] == 4
        and not review["reexecuted"],
        review["integrity"],
    )
    require(
        {item["id"]: item["verdict"] for item in review["now"]}
        == {"columns": "pass", "sequence": "pass", "continuous": "pass"},
        review["now"],
    )
    normal["recheck"] = review["integrity"]
    require(
        actual[1]["steps"]["joint"]["report"]["value"] == checked,
        "Joint transition changed",
    )
    zero = deepcopy(inputs)
    zero["sequence"]["samples"] = [
        {"current": 0, "load": 0} for _ in zero["sequence"]["samples"]
    ]
    # Keep the zero-input control independent of cached checks from the normal trajectory.
    control = project / "zero"
    control.mkdir()
    api.open_project(
        str(control),
        libraries=[str(project / "library"), str(library)],
        workspace=str(control),
    )
    api.operate(
        str(control),
        operation="configure_runtime",
        arguments={"profile": "mechanics", "python": str(python)},
    )
    correct = audit(
        implementation, members, execute(control, implementation, zero, "zero-control")
    )
    broken, execution = negative_case(project, library, python, implementation, zero)
    negative = audit(broken, members, execution, swapped=True)
    require(
        correct["trajectory"] == negative["trajectory"], "Zero-input trajectory changed"
    )
    original_columns = correct["observations"][0]["result"]["report"]["value"]["G"]
    swapped = negative["observations"][0]["result"]["report"]["value"]["G"]
    require(
        original_columns != swapped
        and swapped
        == {"current": original_columns["load"], "load": original_columns["current"]},
        "Columns were not exchanged",
    )
    value = {
        "format": "noema.joint-motion-acceptance/1",
        "passed": True,
        "library": {
            "path": str(library),
            "digest": digest((library / "library.json").read_bytes()),
        },
        "inputs": inputs,
        "fixtures": {
            name: digest((EXAMPLE / name).read_bytes())
            for name in (
                "problem.json",
                "screen.py",
                "joint.py",
                "propagate.py",
                "check_sequence.py",
                "check_joint.py",
            )
        },
        "members": [pin(component) for component in members],
        "selected": selection,
        "single": single,
        "joint": normal,
        "zero": correct,
        "swapped": negative,
    }
    (project / "acceptance.json").write_bytes(canonical(value))
    return value


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("library", type=Path)
    parser.add_argument("--runtime-root", type=Path, required=True)
    args = parser.parse_args()
    record = accept(
        args.project, args.library, args.runtime_root / "env/mechanics/bin/python"
    )
    print(
        json.dumps(
            {
                "passed": record["passed"],
                "joint": record["joint"]["checks"],
                "swapped": record["swapped"]["checks"],
                "selected": record["selected"]["selected"],
            }
        )
    )
