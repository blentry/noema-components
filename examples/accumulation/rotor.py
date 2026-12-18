"""Signed velocity limits, expressed separately from the sampled dynamics."""

from copy import deepcopy


HELD = "urn:noema:study:held-sequence"
LIMITS = "urn:noema:component:sampled-window-limits"


def rotor_policy(values):
    return {
        "state_names": ["position", "velocity"], "dt_s": values["model"]["dt_s"],
        "windows": [{"id": "velocity", "state": "velocity", "index": 1, "unit": "rad/s",
                     **values["window"], "max": values["max_velocity_rad_s"]}],
    }


def from_files(trajectory, policy):
    """Reusable wiring for the ordinary-file control, including the check."""
    inputs = {"trajectory": trajectory, "policy": policy}
    report = {"step": "measure", "pointer": "/report"}
    verify = {**inputs, "report": report}
    steps = [
        {"op": "run", "id": "measure", "effect": "pure", "inputs": inputs,
         "driver": {"kind": "python", "source": "limits/run.py", "runtime": "/usr/bin/python3"}},
        {"op": "run", "id": "verify", "effect": "pure", "inputs": verify, "independent": True,
         "driver": {"kind": "python", "source": "limits/check.py", "function": "check",
                    "runtime": "/usr/bin/python3"}},
    ]
    claims = [
        {"id": "report-integrity", "checks": ["verify"], "arguments": verify, "independent": True},
        {"id": "within-limits", "checks": ["verify"], "arguments": inputs,
         "required": False, "expected": "any", "independent": True, "result": report},
    ]
    return steps, claims, report


def definition(held, limits=None):
    """A single rotor study. Only the accumulated path selects a packaged assessment."""
    dependencies = {"dynamics": {"id": held.id, "revision": held.revision}}
    process = [{"id": "simulate", "op": "call", "component": "dynamics", "effect": "pure",
                "inputs": {name: {"input": name} for name in ("model", "sequence")}}]
    trajectory = {"step": "simulate", "pointer": "/trajectory"}
    policy = {"input": "policy"}
    if limits is None:
        steps, claims, report = from_files(trajectory, policy)
        process.extend(steps)
        policy_port = {"concept": "urn:example:VelocityPolicy", "schema": {"type": "object"}}
        report_port = {"concept": "urn:example:VelocityAssessment", "schema": {"type": "object"}}
    else:
        dependencies["limits"] = {"id": limits.id, "revision": limits.revision}
        process.append({"id": "assess", "op": "call", "component": "limits", "effect": "pure",
                        "inputs": {"trajectory": trajectory, "policy": policy}})
        claims = []
        report = {"step": "assess", "pointer": "/report"}
        policy_port = deepcopy(limits.inputs["policy"])
        report_port = deepcopy(limits.outputs["report"])
    return {
        "format": "noema.component/1", "id": "urn:example:rotor-speed-study", "version": "1",
        "title": "Assess signed rotor speed at the requested boundaries",
        "scope": "Linear rotor in rad and rad/s. No bound between samples.",
        "inputs": {**held.inputs, "policy": policy_port}, "dependencies": dependencies,
        "process": process, "claims": claims,
        "outputs": {"trajectory": {**held.outputs["trajectory"], "binding": trajectory},
                    "report": {**report_port, "binding": report}},
    }


def inputs(raw):
    return {"model": raw["model"], "sequence": raw["sequence"], "policy": rotor_policy(raw)}


def direct(engine, values):
    trajectory = engine.trajectory(values["model"], values["sequence"])
    return {"trajectory": trajectory, "report": engine.limits(trajectory, values["policy"])}
