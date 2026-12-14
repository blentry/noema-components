"""Run motion experiments through MCP, close the service, replay the actual products."""

import argparse
import asyncio
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


TOOLS = Path(__file__).resolve().parent
AUTHOR = TOOLS.parent / "authoring/motion"
sys.path.insert(0, str(TOOLS / "campaign"))

from catalog import digest, write  # noqa: E402
from qualify import connect, require  # noqa: E402
from study import advance  # noqa: E402


CONCEPT = "urn:noema:concept:"
METHOD = "urn:noema:component:motion-verify:6.0.1"
ANSWER = CONCEPT + "MotionVerificationReport"
DEVICES = {
    "A": ("motion-linear", "LinearPositionTable"),
    "B": ("motion-rotary", "RigidRotaryStage"),
    "C": ("motion-transmission", "CompliantRotaryStage"),
}
INCOMING = {
    "sha256": "34d9585bbded3db922608bbc516fb9bbea4887f09e2f066841f8afeeba7e1321",
    # State is the preceding measurement. Raw torque is 16*r - 316*y + 300*z.
    "controller": {"A": [[0]], "B": [[0, 1]], "C": [300], "D": [16, -316], "limit": 5, "dt_s": 0.005},
}


def contrasts(root):
    rotor = root / "B/product"
    return {
        "incumbent": (AUTHOR / "motion-transmission/incumbent.py", INCOMING),
        "rigid": (rotor / "controller.py", json.loads((rotor / "design.json").read_bytes())),
    }


def keep_contrast(directory, label, program, design, report):
    require(digest(program.read_bytes()) == "sha256:" + design["sha256"], "Different rigid program")
    shutil.copyfile(program, directory / (label + ".py"))
    write(directory / (label + "-design.json"), design)
    write(directory / (label + "-report.json"), {k: v for k, v in report.items() if k != "traces"})
    write(directory / (label + "-traces.json"), report["traces"])


def product(directory, model, design, report):
    directory.mkdir(parents=True)
    source = design["program"].encode()
    require(digest(source) == "sha256:" + design["sha256"], "Source digest")
    (directory / "controller.py").write_bytes(source)
    write(directory / "controller.json", design["controller"])
    write(directory / "model.json", model)
    write(directory / "design.json", {k: v for k, v in design.items() if k != "program"})
    write(directory / "report.json", {k: v for k, v in report.items() if k != "traces"})
    write(directory / "traces.json", report["traces"])
    write(directory / "environment.json", {
        "deployment": {"python": "3.12.3", "packages": {}},
        "design": {"python": "3.12.3", "packages": {"numpy": "2.5.5", "scipy": "1.18.1"}},
        "law": "v=[reference,drive_position]. From zero z, u=clip(Cz+Dv), z_next=Az+Bv.",
        "model": "xdot = A x + b u + e d, y_drive = sense*x, y_load = load*x. Zero reset. ZOH.",
        "controller": "controller.py: init(), step(state,time_s,reference,measured_position)",
        "independent_check": "python3 -I -S -B verify.py",
        "scope": "Simulation of listed cases only. Scores use load position at sample boundaries.",
    })
    shutil.copyfile(AUTHOR / "motion-design/LICENSE", directory / "LICENSE")
    shutil.copyfile(AUTHOR / "motion-verify/check.py", directory / "check.py")
    shutil.copyfile(TOOLS / "motion_product.py", directory / "verify.py")


def offline(directory, contrast=None):
    with tempfile.TemporaryDirectory(dir=directory.parent) as temp:
        isolated = Path(temp) / "bundle"
        shutil.copytree(directory, isolated)
        result = subprocess.run(
            ["/usr/bin/python3", "-I", "-S", "-B", isolated / "verify.py", *([contrast] if contrast else [])],
            cwd=temp, env={}, capture_output=True, timeout=60,
        )
        require(result.returncode == 0, result.stderr)
    check = json.loads(result.stdout)
    require(check["verdict"] == ("fail" if contrast else "pass"), check)
    prefix = contrast + "-" if contrast else ""
    write(directory / (prefix + "independent.json"), check)
    return check


async def study(call, root, name, incoming=None):
    key, concept = DEVICES[name]
    case = json.loads((AUTHOR / key / "cases.json").read_bytes())[0]
    question = {
        "relation": "urn:noema:relation:meets-position-limits",
        "arguments": {"bench": CONCEPT + "MotionBench", "controller": CONCEPT + "MotionController"},
        "scope": "urn:noema:scope:finite-position-steps",
    }
    facts = {CONCEPT + concept: case["request"]}
    expected = [key, "motion-design", "motion-verify"]
    title = name
    if incoming:
        title = incoming + "-on-" + name
        facts[CONCEPT + "MotionController"] = contrasts(root)[incoming][1]["controller"]
        expected = [key, "motion-verify"]
    receipt, run = await advance(
        call, root / "motion" / title, facts, target=ANSWER,
        decide=[question], methods={METHOD: "Check all listed cases with one fixed law and an independent RK4 replay."},
    )
    graphs = [c["graph"] for c in receipt["calls"]]
    require(graphs == [f"urn:noema:component:{k}:6.0.0" for k in expected[:-1]] + [METHOD], graphs)
    (decision,) = run["decisions"]
    verdict = "fail" if incoming else "pass"
    require(run["accepted"] is True and decision["verdict"] == verdict and decision["evidence"], decision)
    require(any(item["graph"] == METHOD and item["checks"] for item in decision["evidence"]), decision)
    data = run["data"]
    report = data[ANSWER]
    require(report["value"]["decision"]["verdict"] == verdict, report["value"]["metrics"])
    if incoming:
        require(report["inputs"]["controller"] == facts[CONCEPT + "MotionController"], report["inputs"])
        return receipt, report
    design = data[CONCEPT + "MotionDesignReport"]["value"]
    require(report["inputs"]["controller"] == design["controller"], report["inputs"])
    model = {"design": data[CONCEPT + "MotionDesignRequest"], "bench": report["request"], "physical": case["request"]}
    product(root / name / "product", model, design, report["value"])
    return receipt, report


async def main(root, library):
    root.mkdir(parents=True, exist_ok=True)
    require((library / "library.json").is_file() and not any(root.iterdir()), "Use an empty project and a populated library")
    receipts = {}
    negative = {}
    # Use a new project for each test so an earlier report cannot replace a requested replay.
    for name, label in (("A", None), ("B", None), ("C", "incumbent"), ("C", "rigid"), ("C", None)):
        title = label + "-on-" + name if label else name
        project = root / "projects" / title
        project.mkdir(parents=True)
        async with connect(project, library, root / ".noema/store") as call:
            await call("open-project")
            receipts[title], report = await study(call, root, name, label)
        if label:
            negative[label] = report
    for label, (program, design) in contrasts(root).items():
        require(negative[label]["request"] == report["request"], "Different transmission bench")
        keep_contrast(root / "C/product", label, program, design, negative[label]["value"])
    results = {name: offline(root / name / "product") for name in DEVICES}
    for label in negative:
        results[label + "-on-C"] = offline(root / "C/product", label)
    write(root / "motion.json", {"receipts": receipts, "results": results})
    print(json.dumps(results, sort_keys=True), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("library", type=Path)
    args = parser.parse_args()
    asyncio.run(main(args.project.resolve(), args.library.resolve()))
