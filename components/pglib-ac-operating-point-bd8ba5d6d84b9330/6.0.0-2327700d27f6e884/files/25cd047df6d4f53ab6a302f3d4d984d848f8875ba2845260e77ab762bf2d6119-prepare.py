"""Turn the definition's pinned materials into the request for the process component."""

import hashlib
import os
from pathlib import Path
from shutil import which


def digest(raw):
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def pin(raw):
    return {"@id": "urn:noema:blob:" + digest(raw)}


def run(inputs, parameters):
    source = parameters["entry"]
    resources = parameters["resources"]
    packages = parameters["packages"]
    tools = {}
    for name, command in parameters.get("commands", {}).items():
        executable = which(os.environ.get(name, command))
        if not executable:
            raise FileNotFoundError(f"Missing tool {name} ({command})")
        tools[name] = str(Path(executable).absolute())
    options = {key: tools[name] for key, name in parameters.get("options", {}).items()}
    job = {
        "child_inputs": inputs,
        "component_parameters": options,
        "python_executable": parameters["python"],
        "expected_python_version": parameters["python_version"],
        "entry_source": pin(source),
        "entry_source_digest": digest(source),
        "entry_file": parameters["path"],
        "function": "run",
        "resources": {name: pin(data) for name, data in resources.items()},
        "resource_digests": {name: digest(data) for name, data in resources.items()},
        "expected_packages": packages,
        "packages": packages,
        "tools": tools,
    }
    return {"job": job}


def deliver(inputs, parameters):
    invocation = inputs["receipt"]
    extras = {k: v for k, v in inputs.items() if k not in {"request", "receipt"}}
    return {
        "report": {
            "request": inputs["request"],
            **({"inputs": extras} if extras else {}),
            "value": invocation["result"]["result"],
            "environment": invocation["environment"],
            "scope": parameters["scope"],
        }
    }


def unwrap(inputs, parameters):
    return {"value": inputs["report"]["value"]}


def select(inputs, parameters):
    return {"request": {key: inputs["request"][key] for key in parameters["fields"]}}


def acquisition(inputs, parameters):
    return {"request": inputs["request"]["acquisition"]}


def condition(inputs, parameters):
    return {
        "request": {
            **inputs["request"]["signal_chain"],
            "acquired_segment": inputs["segment"],
        }
    }
