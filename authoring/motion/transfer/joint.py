"""Compute a held transition and its trajectory in one mechanics process."""

import sys
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path

from propagate import run as propagate
from transition import transition


def run(inputs, parameters):
    source = Path(__file__).with_name("transition.py")
    env = parameters["environment"]
    if sys.version.split()[0] != env["python"] or any(
        version(k) != v for k, v in env["packages"].items()
    ):
        raise ValueError("The transition's declared runtime is required")
    report = {
        "scope": parameters["scope"],
        "request": inputs["request"],
        "value": transition(inputs["request"]),
        "environment": {**env, "entry_sha256": sha256(source.read_bytes()).hexdigest()},
    }
    result = propagate({"report": report, "sequence": inputs["sequence"]}, {})
    return {"report": report, **result}
