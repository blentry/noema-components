"""Use the same source file as a delivered or imported transition."""

from pathlib import Path
from runpy import run_path


transition = run_path(str(Path(__file__).parent / "resources/transition.py"))["transition"]


def run(inputs, parameters):
    return {"result": transition(inputs["request"])}
