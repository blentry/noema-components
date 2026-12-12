"""Rebuild and qualify the portable engineering release on a fresh host directory."""

import argparse
import base64
import hashlib
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PYTHON = "/usr/bin/python3"
ENV = [
    "/usr/bin/env",
    "NOEMA_RUNTIME=/runtime",
    "NOEMA_ASIC_ROOT=/runtime/asic",
    "MF6_EXE=/runtime/mf6/mf6",
    "OPENBLAS_NUM_THREADS=1",
    "OMP_NUM_THREADS=1",
    "PYTHONDONTWRITEBYTECODE=1",
    "/runtime/env/core/bin/python",
]
CAMPAIGN = "/kit/library/tools/campaign/"


def products(target):
    formats = {
        "dual-pump-asic": ("gds_base64", "gds_sha256", "controller.gds"),
        "dual-pump-pmod-stimulus": (
            "artifact_bundle_base64",
            "artifact_bundle_sha256",
            "board.zip",
        ),
        "france-lambert93-reprojection": ("geopackage_base64", "artifact_sha256", "france.gpkg"),
        "survey-data-product": ("database_base64", "database_sha256", "antarctic-survey.sqlite"),
        "roman-wheel": ("wheel_base64", "sha256", None),
    }
    output = target / "products"
    output.mkdir(exist_ok=True)
    seen = {}
    for name, (field, key, filename) in formats.items():
        for path in (target / "results").glob(f"*/artifacts/{name}/*.json"):
            report = json.loads(path.read_bytes())["value"]
            product = filename or report["filename"]
            data = base64.b64decode(report[field], validate=True)
            digest = hashlib.sha256(data).hexdigest()
            if (
                Path(product).name != product
                or digest != report[key]
                or seen.setdefault(product, digest) != digest
            ):
                raise ValueError(f"Invalid product in {path}")
            (output / product).write_bytes(data)
    if len(seen) != 6:
        raise ValueError("Incomplete product export")
    (output / "sha256.json").write_text(json.dumps(seen, indent=2) + "\n")


def inventory(kit):
    result = {}
    for file in sorted(kit.rglob("*")):
        if file.is_file() and file != kit / "inventory.json":
            with file.open("rb") as stream:
                result[file.relative_to(kit).as_posix()] = hashlib.file_digest(
                    stream, "sha256"
                ).hexdigest()
    return result


def groups(kit):
    folders = {
        "building": "building",
        "electronics": "devices",
        "integration": "devices",
        "mechanics": "fields",
        "earth": "earth",
        "digital": "software",
        "transport": "software",
        "core": "software",
        "health": "health",
    }
    result = {}
    for spec in sorted((kit / "library/authoring").glob("*/*/spec.json")):
        key = spec.parent.name
        group = folders[spec.parents[1].name]
        if key in ("medical-device", "scientific-instrument"):
            group = "health"
        result.setdefault(group, []).append(key)
    if sorted(sum(result.values(), [])) != sorted(json.loads((kit / "freeze.json").read_bytes())):
        raise ValueError("Authoring sources do not match frozen release")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kit", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--step", choices=["all", "build", "cases", "audit"], default="all")
    args = parser.parse_args()
    kit, target = args.kit.resolve(), args.target.resolve()
    if target == kit or kit in target.parents or target in kit.parents:
        parser.error("Kit and target need separate directories")
    if inventory(kit) != json.loads((kit / "inventory.json").read_bytes()):
        raise ValueError("Portable files differ from inventory")
    native = [PYTHON, "-I", kit / "native/offline_native.py"]
    isolated = [*native, "run", kit, target, "--"]
    batches = groups(kit)
    if args.step in ("all", "build"):
        if target.exists() and any(target.iterdir()):
            parser.error("Build requires a fresh target directory")
        target.mkdir(parents=True, exist_ok=True)
        subprocess.run(["unshare", "-Urn", *native, "rebuild", kit, target], check=True)
        for name in ("python", "asic", "mf6"):
            options = ["--core-source", "/kit/core"] if name == "python" else []
            subprocess.run(
                [
                    *isolated,
                    PYTHON,
                    "-I",
                    f"/kit/{name}/offline_{name}.py",
                    "rebuild",
                    "/kit",
                    "/runtime",
                    *options,
                ],
                check=True,
            )
        metadata = json.loads((kit / "python/manifest.json").read_bytes())
        installed = json.loads((target / "env/core/offline.json").read_bytes())
        if installed["wheel"]["inputs"] != metadata["wheels"][metadata["core"]]["inputs"]:
            raise ValueError("Rebuilt core differs from frozen source inputs")

    def qualify(group):
        print("Starting", group, flush=True)
        with (target / f"{group}.log").open("x") as log:
            subprocess.run(
                [
                    *isolated,
                    *ENV,
                    CAMPAIGN + "qualify.py",
                    "/runtime/results/" + group,
                    "/kit/library",
                    "--lock",
                    "/kit/freeze.json",
                    *batches[group],
                ],
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
            )
        print("Finished", group, flush=True)

    if args.step in ("all", "cases"):
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            list(pool.map(qualify, batches))
    if args.step in ("all", "audit"):
        projects = ["/runtime/results/" + group for group in batches]
        subprocess.run([*isolated, *ENV, CAMPAIGN + "regressions.py"], check=True)
        subprocess.run(
            [*isolated, *ENV, CAMPAIGN + "handoff.py", "/runtime/handoff", "/kit/library"],
            check=True,
        )
        audit = subprocess.run(
            [
                *isolated,
                PYTHON,
                "-I",
                "/kit/library/tools/verify_publication.py",
                "/kit/library",
                *projects,
            ],
            check=True,
            stdout=subprocess.PIPE,
        )
        (target / "audit.json").write_bytes(audit.stdout)
        print(audit.stdout.decode(), flush=True)
        products(target)
        with (target / "import.json").open("w") as report:
            subprocess.run(
                [*isolated, *ENV, CAMPAIGN + "reimport.py", "/runtime/imports", *projects],
                check=True,
                stdout=report,
            )
        print("Evidence imported and checked twice. See", target / "import.json")


if __name__ == "__main__":
    main()
