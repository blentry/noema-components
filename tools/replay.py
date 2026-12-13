"""Rebuild and qualify the portable engineering release on a fresh host directory."""

import argparse
import base64
import hashlib
import json
import re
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
FORMATS = {
    "dual-pump-asic": ("gds_base64", "gds_sha256", "controller.gds"),
    "dual-pump-pmod-stimulus": ("artifact_bundle_base64", "artifact_bundle_sha256", "board.zip"),
    "france-lambert93-reprojection": ("geopackage_base64", "artifact_sha256", "france.gpkg"),
    "survey-data-product": ("database_base64", "database_sha256", "antarctic-survey.sqlite"),
    "roman-wheel": ("wheel_base64", "sha256", None),
    "python-offline-product": ("archive_base64", "digest", None),
}


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate entry {key}")
        result[key] = value
    return result


def load(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def products(kit, target, batches):
    declarations = unique(
        (load(path)["key"], path) for path in (kit / "library/authoring").glob("*/*/spec.json")
    )
    source = declarations["roman-wheel"]
    wheels = unique(
        (Path(name).name, checksum(source.parent / name))
        for name in load(source)["resources"]
        if name.endswith(".whl")
    )
    if not wheels:
        raise ValueError("Missing declared wheel products")
    apps = unique(
        (case["id"], case["request"]["filename"])
        for case in load(declarations["python-offline-product"].with_name("cases.json"))
    )
    if not apps or any(not re.fullmatch(r"[\w-]+\.pyz", filename) for filename in apps.values()):
        raise ValueError("Invalid declared Python applications")
    output = target / "products"
    output.mkdir()
    seen = {}
    for group, components in batches.items():
        for name in components.keys() & FORMATS.keys():
            field, key, filename = FORMATS[name]
            for case in components[name]:
                path = target / "results" / group / "artifacts" / name / (case + ".json")
                report = load(path)["value"]
                product = filename or report["filename"]
                data = base64.b64decode(report[field], validate=True)
                digest = hashlib.sha256(data).hexdigest()
                app = name == "python-offline-product"
                if (
                    not data
                    or ("sha256:" + digest if app else digest) != report[key]
                    or (app and apps[case] != product)
                    or (name == "roman-wheel" and wheels.get(product) != digest)
                    or seen.setdefault(product, digest) != digest
                ):
                    raise ValueError(f"Invalid product in {path}")
                (output / product).write_bytes(data)
    required = (
        {name for _, _, name in FORMATS.values() if name} | wheels.keys() | set(apps.values())
    )
    if seen.keys() != required or inventory(output) != seen:
        raise ValueError("Incomplete product export")
    (output / "sha256.json").write_text(json.dumps(seen, sort_keys=True, indent=2) + "\n")


def inventory(kit):
    result = {}
    for file in sorted(kit.rglob("*")):
        if file.is_symlink():
            raise ValueError(f"Unexpected portable link {file}")
        if file.is_file() and file != kit / "inventory.json":
            result[file.relative_to(kit).as_posix()] = checksum(file)
    return result


def groups(kit):
    library = kit / "library"
    result = subprocess.check_output(
        [PYTHON, "-I", library / "tools/verify_publication.py", library, "--schedule"]
    )
    batches = json.loads(result, object_pairs_hook=unique)
    missing = FORMATS.keys() - {key for batch in batches.values() for key in batch}
    if missing:
        raise ValueError(f"Missing product components: {sorted(missing)}")
    return batches


def check_runtime(kit, target):
    manifest = kit / "python/manifest.json"
    metadata = load(manifest)
    expected = checksum(manifest)
    for profile in metadata["profiles"].keys() - {"build"}:
        installed = load(target / "env" / profile / "offline.json")
        if installed["manifest"] != expected or installed["profile"] != profile:
            raise ValueError(f"Unexpected runtime profile: {profile}")
        if (
            profile == "core"
            and installed["wheel"]["inputs"] != metadata["wheels"][metadata["core"]]["inputs"]
        ):
            raise ValueError("Rebuilt core differs from frozen source inputs")
    native = load(kit / "native/manifest.json")
    if load(target / "native/usr/share/noema/native.json") != {
        k: native[k] for k in ("system", "packages", "external")
    }:
        raise ValueError("Unexpected native runtime")
    for tool in native["external"]:
        executable = target / "native" / tool["executable"].lstrip("/")
        if checksum(executable) != tool["executable_sha256"]:
            raise ValueError(f"Unexpected native executable {executable}")
    for layer in ("asic", "mf6"):
        for name, digest in load(kit / layer / "manifest.json")["files"].items():
            if checksum(target / layer / name) != digest:
                raise ValueError(f"Unexpected {layer} runtime file {name}")


def check_results(kit, target, batches):
    results = target / "results"
    if {p.name for p in results.iterdir()} != batches.keys():
        raise ValueError("Incomplete or unexpected result groups")
    frozen = load(kit / "freeze.json")
    for group, batch in batches.items():
        project = results / group
        if load(project / "freeze.json") != {k: frozen[k] for k in batch}:
            raise ValueError(f"Unexpected group freeze: {group}")
        for key, names in batch.items():
            receipt = load(project / "receipts" / (key + ".json"))
            if sorted(c["id"] for c in receipt["cases"]) != sorted(names):
                raise ValueError(f"Wrong cases: {group}/{key}")


def check_reports(target, batches, audit, imports):
    expected = {key: len(ids) for batch in batches.values() for key, ids in batch.items()}
    total = sum(len(ids) for batch in batches.values() for ids in batch.values())
    if (
        audit["status"] != "passed"
        or imports["status"] != "passed"
        or audit["projects"] != len(batches)
        or audit["revisions"] != len(expected)
        or audit["unique_cases"] != sum(expected.values())
        or audit["receipts"] != total
        or audit["claim_results"] != 2 * total
        or imports["cases"] != total
    ):
        raise ValueError("Incomplete qualification or reimport")
    projects = unique((p["project"], p) for p in imports["projects"])
    if projects.keys() != {"/runtime/results/" + group for group in batches}:
        raise ValueError("Wrong imported projects")
    for group, batch in batches.items():
        result = projects["/runtime/results/" + group]
        export = load(target / "results" / group / "export.json")
        counts = {key: len(ids) for key, ids in batch.items()}
        if (
            result["repeated_import"] is not True
            or result["components"] != counts
            or result["cases"] != sum(counts.values())
            or any(result[k] != export[k] for k in ("graphs", "blobs"))
        ):
            raise ValueError(f"Incomplete reimport: {group}")


def check_studies(target):
    studies = load(target / "studies/natural.json")
    receipts = studies["receipts"]
    expected = {
        "storage": (3, 0),
        "reprice": (1, 2),
        "redispatch": (2, 1),
        "instrument": (2, 0),
        "detached": (1, 1),
    }
    if receipts.keys() != expected.keys() or studies["instrument"] != {
        "first": "pass",
        "detached": "unknown",
    }:
        raise ValueError("Incomplete natural studies")
    for name, (calls, reused) in expected.items():
        receipt = receipts[name]
        folder = target / "studies/natural" / name
        run = load(folder / "run.json")
        plan = load(folder / "plan.json")
        proposal = load(folder / "proposal.json")
        draft = load(folder / "draft.json")
        (chosen,) = (c for c in plan["candidates"] if c["id"] == plan["selected"])
        history = {
            (p["execution"], p["data_key"])
            for step in chosen["steps"]
            for p in step["inputs"]
            if "execution" in p
        }
        if (
            receipt["count"] != calls
            or len(receipt["calls"]) != calls
            or len(history) != reused
            or history != {(s["execution"], s["key"]) for s in receipt["reused"]}
            or draft["document"]["@id"] != receipt["goal"]
            or draft["missing_values"]
            or proposal["proposal_graph"] != receipt["proposal"]
            or receipt["candidate"] not in {c["id"] for c in proposal["candidates"]}
            or plan["submitted_calls"] != receipt["calls"]
            or plan["goal"] != receipt["goal"]
            or plan["status"] != "ready"
            or plan["plan_graph"] != receipt["plan"]
            or run["plan"] != receipt["plan"]
            or run["status"] != "completed"
            or run["accepted"] is not True
            or run["judgment"] != receipt["judgment"]
            or run["execution"] != receipt["execution"]
        ):
            raise ValueError(f"Incomplete study: {name}")
    return len(receipts)


def check_detached(kit, target):
    root = target / "detached"
    detached = load(root / "acceptance.json")
    program, feedback = detached["program"], detached["feedback"]
    if (
        program["archive"] != "sha256:" + checksum(root / "wheel.pyz")
        or program["standalone"]["mass_flow_rejected"] is not True
        or set(feedback) != {"heat-pump-control-policy", "heat-pump-threshold-policy"}
    ):
        raise ValueError("Incomplete detached products")
    index = load(kit / "library/library.json")
    graphs = unique((row["graph"], row["digest"]) for row in index["revisions"])
    for folder, records in [("solver", [program]), ("loop", feedback.values())]:
        manifest = load(root / folder / "manifest.json")
        pin = graphs[manifest["graph"]]
        if pin != manifest["graph_digest"] or any(r["source_graph_digest"] != pin for r in records):
            raise ValueError(f"Wrong detached source revision: {folder}")
        for path, digest in manifest["files"].items():
            if digest != "sha256:" + checksum(root / folder / path):
                raise ValueError(f"Changed detached material: {path}")
    for key, record in feedback.items():
        if (
            record["report_digest"] != "sha256:" + checksum(root / f"{key}.json")
            or record["standalone"]["same_trajectory"] is not True
            or record["standalone"]["policy_calls"] != [0, 96, 96]
        ):
            raise ValueError(f"Incomplete feedback record: {key}")
    return {"detached_programs": 1, "feedback_policies": len(feedback)}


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
    if args.jobs < 1:
        parser.error("Jobs must be positive")
    if inventory(kit) != load(kit / "inventory.json"):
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
    check_runtime(kit, target)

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
        if (target / "results").exists():
            parser.error("Cases require a fresh results directory")
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            list(pool.map(qualify, batches))
    if args.step != "build":
        check_results(kit, target, batches)
    if args.step in ("all", "audit"):
        if (target / "audit.json").exists():
            parser.error("Target already audited")
        projects = ["/runtime/results/" + group for group in batches]
        checks = [
            [CAMPAIGN + "natural_studies.py", "/runtime/studies", "/kit/library"],
            [
                "/kit/library/tools/accept_products.py",
                "/runtime/detached",
                "--library",
                "/kit/library",
            ],
            [CAMPAIGN + "regressions.py"],
            [CAMPAIGN + "handoff.py", "/runtime/handoff", "/kit/library"],
        ]

        def execute(command):
            print("Starting", command[0], flush=True)
            subprocess.run([*isolated, *ENV, *command], check=True)

        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            list(pool.map(execute, checks))
        extra = {"studies": check_studies(target), **check_detached(kit, target)}
        audit = subprocess.run(
            [
                *isolated,
                *ENV,
                "-I",
                "/kit/library/tools/verify_publication.py",
                "--core",
                "/kit/core",
                "/kit/library",
                *projects,
            ],
            check=True,
            stdout=subprocess.PIPE,
        )
        products(kit, target, batches)
        with (target / "import.json").open("w") as report:
            subprocess.run(
                [*isolated, *ENV, CAMPAIGN + "reimport.py", "/runtime/imports", *projects],
                check=True,
                stdout=report,
            )
        summary = json.loads(audit.stdout, object_pairs_hook=unique)
        check_reports(target, batches, summary, load(target / "import.json"))
        summary.update(extra)
        (target / "audit.json").write_text(json.dumps(summary, indent=2) + "\n")
        print(json.dumps(summary), flush=True)
        print("Evidence imported and checked twice. See", target / "import.json")


if __name__ == "__main__":
    main()
