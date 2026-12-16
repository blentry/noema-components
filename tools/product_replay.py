"""Generate and independently replay the products of explicit component runs."""

from __future__ import annotations

import base64
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile

from noema import components
from noema.model import canonical, digest

ROOT = Path(__file__).resolve().parents[1]


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(canonical(value))


def command(argv, *, cwd, value=None):
    trial = subprocess.run(
        [str(item) for item in argv],
        cwd=cwd,
        env={},
        input=None if value is None else canonical(value),
        capture_output=True,
        timeout=900,
        check=False,
    )
    if trial.returncode:
        raise AssertionError(
            {
                "argv": [str(item) for item in argv],
                "returncode": trial.returncode,
                "stderr": trial.stderr.decode(errors="replace")[-4000:],
            }
        )
    return json.loads(trial.stdout)


def motion(directory, model, design, report):
    directory.mkdir(parents=True, exist_ok=True)
    source = design["program"].encode()
    if digest(source) != "sha256:" + design["sha256"]:
        raise AssertionError("Controller source differs from its design")
    (directory / "controller.py").write_bytes(source)
    write(directory / "controller.json", design["controller"])
    write(directory / "model.json", model)
    write(
        directory / "design.json",
        {key: value for key, value in design.items() if key != "program"},
    )
    write(
        directory / "report.json",
        {key: value for key, value in report.items() if key != "traces"},
    )
    write(directory / "traces.json", report["traces"])
    shutil.copyfile(
        ROOT / "authoring/motion/motion-design/LICENSE", directory / "LICENSE"
    )
    shutil.copyfile(
        ROOT / "authoring/motion/motion-verify/check.py", directory / "check.py"
    )
    shutil.copyfile(ROOT / "tools/motion_product.py", directory / "verify.py")
    return replay_motion(directory)


def replay_motion(directory, contrast=None):
    with tempfile.TemporaryDirectory(prefix="noema-motion-detached-") as temporary:
        detached = Path(temporary) / "product"
        shutil.copytree(directory, detached)
        trial = command(
            [
                "/usr/bin/python3",
                "-I",
                "-S",
                "-B",
                detached / "verify.py",
                *([contrast] if contrast else []),
            ],
            cwd=temporary,
        )
    if trial["verdict"] != ("fail" if contrast else "pass"):
        raise AssertionError(trial)
    write(
        directory / ((contrast + "-" if contrast else "") + "independent.json"), trial
    )
    return trial


def motion_contrast(directory, label, source, design, report):
    if digest(source.read_bytes()) != "sha256:" + design["sha256"]:
        raise AssertionError(
            "The comparison controller differs from its registered source"
        )
    shutil.copyfile(source, directory / (label + ".py"))
    write(directory / (label + "-design.json"), design)
    write(
        directory / (label + "-report.json"),
        {key: value for key, value in report.items() if key != "traces"},
    )
    write(directory / (label + "-traces.json"), report["traces"])
    return replay_motion(directory, label)


def python_product(directory, product, balance):
    directory.mkdir(parents=True, exist_ok=True)
    raw = base64.b64decode(product["archive_base64"], validate=True)
    if digest(raw) != product["digest"]:
        raise AssertionError("Archive differs from its pinned output")
    path = directory / product["filename"]
    path.write_bytes(raw)
    with ZipFile(path) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        if manifest != product["manifest"]:
            raise AssertionError("ZIP manifest differs from the reported manifest")
        for name in ("__main__.py", "balance.py", "LICENSE"):
            expected = (
                balance / name if name == "LICENSE" else balance / "resources" / name
            )
            if archive.read(name) != expected.read_bytes():
                raise AssertionError(
                    "Generated product adapted its declared source " + name
                )
    inputs = {
        "wheel_force_N": -1050,
        "resistance_N": 50,
        "projection": 0,
        "distance_m": 5,
    }
    output = command(
        ["/usr/bin/python3", "-I", "-S", "-B", path], cwd=directory, value=inputs
    )
    if (output["work_J"], output["positive_work_J"], output["acceleration_mps2"]) != (
        -5250,
        0,
        -1,
    ):
        raise AssertionError(output)
    for name in ("balance.py", "model.json"):
        if output["used"][name] != manifest["digests"][name]:
            raise AssertionError(name)
    rejected = subprocess.run(
        ["/usr/bin/python3", "-I", "-S", "-B", str(path)],
        cwd=directory,
        env={},
        input=canonical(dict(inputs, mass_flow_kg_s=4)),
        capture_output=True,
        timeout=15,
        check=False,
    )
    if not rejected.returncode or b"fixed-mass" not in rejected.stderr:
        raise AssertionError(
            "Variable-mass input was accepted by the fixed-mass program"
        )
    result = {
        "input": inputs,
        "output": output,
        "mass_flow_rejected": True,
        "archive": product["digest"],
    }
    write(directory / "independent.json", result)
    return result


def feedback(directory, library, report, python):
    component = components.resolve(
        "urn:noema:component:boptest-building-energy-closed-loop", [library]
    )
    manifest = components.delivery(
        component, directory, group="loop", libraries=[library]
    )
    (group,) = manifest["groups"][:1]
    record = {"request": report["request"], "policy": report["inputs"]["policy"]}
    probe = """
import json,runpy,sys
result=runpy.run_path(sys.argv[1])[sys.argv[2]](json.load(sys.stdin),{})
if 'noema' in sys.modules:
    raise RuntimeError('Standalone replay imported Noema')
json.dump(result['result'],sys.stdout,allow_nan=False)
"""
    actual = command(
        [
            python,
            "-I",
            "-B",
            "-c",
            probe,
            directory / group["entry"],
            group["function"],
        ],
        cwd=directory,
        value=record,
    )
    if actual != report["value"]:
        raise AssertionError(
            "Detached building replay differs from the recorded trajectories"
        )
    result = {
        "same_trajectory": True,
        "policy": report["inputs"]["policy"],
        "calls": [item["policy_calls"] for item in actual["scenarios"]],
    }
    write(directory / "independent.json", result)
    return result
