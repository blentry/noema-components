"""Replay the deployed controller independently with only Python 3.12."""

import argparse
import hashlib
import json
from pathlib import Path
import runpy


def replay(directory, contrast=None):
    def read(name):
        return json.loads((directory / (name + ".json")).read_bytes())

    prefix = contrast + "-" if contrast else ""
    code = directory / ((contrast or "controller") + ".py")
    design = read(prefix + "design")
    if hashlib.sha256(code.read_bytes()).hexdigest() != design["sha256"]:
        raise ValueError("Controller digest mismatch")
    deployed = runpy.run_path(str(code))
    if contrast != "incumbent" and deployed["LAW"] != design["controller"]:
        raise ValueError("Different realized law")
    reference = runpy.run_path(str(directory / "check.py"))
    bench = read("model")["bench"]
    trajectories, scores = {}, {}
    for case in bench["cases"]:
        name = case["id"]
        if name in scores:
            raise ValueError("Duplicate case")
        trajectory, metrics = reference["reference"](case, bench, deployed["init"], deployed["step"])
        trajectories[name], scores[name] = trajectory, metrics
    status = "pass" if scores and all(v["passed"] for v in scores.values()) else "fail"
    report = read(prefix + "report")
    if not (
        reference["agrees"](read(prefix + "traces"), trajectories)
        and reference["agrees"](report["metrics"], scores)
        and report["decision"]["verdict"] == status
    ):
        raise ValueError("Independent controller replay differs")
    return {"verdict": status, "metrics": scores, "controller_sha256": design["sha256"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contrast", nargs="?", choices=("incumbent", "rigid"))
    result = replay(Path(__file__).resolve().parent, parser.parse_args().contrast)
    print(json.dumps(result, allow_nan=False, sort_keys=True))
