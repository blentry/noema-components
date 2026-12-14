"""Finish a prepared kit using the published library and reviewed freeze."""

import argparse
import json
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import offline_asic
import offline_mf6
import offline_native
import offline_python
import verify_publication as audit
from replay import (
    METHOD_SUITES,
    PREVIOUS_INVENTORY,
    checksum,
    groups,
    inventory,
    load,
    release,
    unique,
)


def layers(kit, repo):
    archives = {"native": offline_native, "asic": offline_asic, "mf6": offline_mf6}
    if {p.name for p in kit.iterdir()} != {*archives, "python"}:
        raise ValueError("Expected a new kit containing only native, python, asic and mf6")
    for layer, tool in {**archives, "python": offline_python}.items():
        folder = kit / layer
        script = f"offline_{layer}.py"
        if (folder / script).read_bytes() != Path(tool.__file__).read_bytes():
            raise ValueError(f"Rebuild script changed: {script}")
        if layer == "python":
            continue
        manifest = load(folder / "manifest.json")
        archive = folder / tool.ARCHIVE
        expected = {script, "manifest.json", archive.name}
        if manifest["archive"] != archive.name or checksum(archive) != manifest["sha256"]:
            raise ValueError(f"Invalid archive {archive}")
        if layer == "native":
            sums = unique(
                (name, value)
                for line in (folder / "SHA256SUMS").read_text().splitlines()
                for value, name in [line.split("  ", 1)]
            )
            if archive.stat().st_size != manifest["bytes"] or sums != {
                archive.name: manifest["sha256"],
                script: checksum(folder / script),
                "manifest.json": checksum(folder / "manifest.json"),
            }:
                raise ValueError("Native layer checksums differ")
            expected.add("SHA256SUMS")
        elif layer == "mf6" and manifest != offline_mf6.MANIFEST:
            raise ValueError("Unpinned MODFLOW release")
        elif (
            layer == "asic"
            and not {"bin/openroad", "sky130hd/sky130hd.lyt"} <= manifest["files"].keys()
        ):
            raise ValueError("Incomplete ASIC release")
        audit.inventory(folder, expected)
    metadata = offline_python.verify(kit / "python")
    if (
        checksum(repo / "authoring/building/offline/requirements.lock")
        != metadata["building_lock_sha256"]
    ):
        raise ValueError("Building requirements have changed")
    return metadata["wheels"][metadata["core"]]["inputs"]


def copy_core(core, destination, inputs):
    names = {
        p.relative_to(core).as_posix()
        for p in (core / "src/noema").rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p.suffix not in {".pyc", ".pyo", ".pyd"}
    }
    names.update(
        name
        for name in ("pyproject.toml", "uv.lock", "MANIFEST.in", "README.md")
        if (core / name).is_file()
    )
    if names != inputs.keys():
        raise ValueError(f"Core inventory changed: {sorted(names ^ inputs.keys())}")
    for name, digest in inputs.items():
        dest = destination / name
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(core / name, dest)
        if checksum(dest) != digest:
            raise ValueError(f"Core has changed: {name}")
    audit.core_pins(destination)


def copy_method_suites(core, destination):
    # Keep tests off the implementation path: imports must resolve to the rebuilt wheel.
    paths = [
        "tests/__init__.py",
        "tests/evidence/__init__.py",
        "tests/execution/__init__.py",
        "tests/knowledge/__init__.py",
        "tests/planning/__init__.py",
        "tests/support/__init__.py",
        "tests/support/vocabulary.py",
        "tests/support/assessment.py",
        "tests/support/planning.py",
        "tests/support/workflow.py",
        *(suite.replace(".", "/") + ".py" for suite in METHOD_SUITES),
    ]
    for path in paths:
        (destination / path).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(core / path, destination / path)


def copy_baseline(previous, stage):
    folder = stage / "verification/previous"
    folder.mkdir()
    shutil.copyfile(previous / "inventory.json", folder / "inventory.json")
    if checksum(folder / "inventory.json") != PREVIOUS_INVENTORY:
        raise ValueError("Expected the frozen kit-2 inventory")
    shutil.copyfile(previous / "freeze.json", folder / "freeze.json")
    shutil.copyfile(previous / "library/library.json", folder / "library.json")
    shutil.copyfile(previous / "verification/prior.json", stage / "verification/prior.json")


def check_staging(project, releases, frozen, cohort):
    reviews = load(project / "review.json")
    if reviews.keys() != frozen.keys() or (project / "errors").exists():
        raise ValueError("Incomplete staging review")
    audit.inventory(project / "receipts", {key + ".json" for key in frozen})
    for key, item in frozen.items():
        release = releases[item["revision"]]
        spec = release.spec
        review = reviews[key]
        receipt = load(project / "receipts" / (key + ".json"))
        candidates = [{k: c[k] for k in ("component", "graph")} for c in review["candidates"]]
        stage = cohort(key)
        references = {c["graph"] for c in candidates + review["compared"]}
        references.update(spec["dependencies"].values())
        if (
            type(review["cohort"]) is not int
            or review["cohort"] != stage
            or any(cohort(releases[g].spec["key"]) > stage for g in references if g in releases)
            or review["graph"] != release.name
            or review["draft"] != item["draft"]
            or review["decision"] != spec["decision"]
            or review["compared"] != spec["compared"]
            or review["missing"]
            or any(c not in spec["compared"] for c in candidates)
            or receipt["graph"] != release.name
            or receipt["component"] != spec["component"]
            or receipt["cases"] != []
        ):
            raise ValueError(f"Staging review or publication differs: {key}")
        audit.publication_receipt(receipt["publication"], release, releases)
    print(f"Checked {len(reviews)} staging reviews and admission receipts")


def check_drafts(library, project=None):
    sys.path[:0] = [str(library / "tools/campaign"), str(library.parent / "core/src")]
    try:
        from catalog import cohort, load as studies
        from declaration import Revision
    finally:
        del sys.path[:2]

    releases, frozen = audit.library(library, check_graphs=True)
    if project is not None:
        check_staging(project, releases, frozen, cohort)
    catalog = studies(authoring=library / "authoring")
    if catalog.keys() != frozen.keys():
        raise ValueError("Catalog differs from freeze")
    with TemporaryDirectory() as temp:
        for key, study in catalog.items():
            revision = Revision(study, catalog, Path(temp) / key)
            document = audit.raw(revision.document())
            release = releases[study.graph]
            if (
                audit.digest(document) != frozen[key]["draft"]
                or revision.files.keys() != release.materials.keys()
                or audit.rdf_digest(document) != release.digest
            ):
                raise ValueError(f"Draft differs from frozen publication: {key}")


def copy_library(repo, library, publication):
    library.mkdir()
    shutil.copyfile(publication / "library.json", library / "library.json")
    shutil.copytree(publication / "components", library / "components")
    for part in ("authoring", "tools/bindings", "tools/campaign"):
        shutil.copytree(
            repo / part,
            library / part,
            ignore=shutil.ignore_patterns(
                "__pycache__",
                "*.pyc",
                ".noema",
                "build",
                "build-rev*",
                "campaigns",
                "offline",
                "outputs",
                "evidence",
                "*.egg-info",
                "*.kicad_prl",
                ".ruff_cache",
            ),
        )
    for script in (
        "verify_publication.py",
        "accept_products.py",
        "motion_study.py",
        "motion_product.py",
        "compare_policies.py",
    ):
        shutil.copyfile(repo / "tools" / script, library / "tools" / script)
    shutil.copytree(repo / "docs", library / "docs")
    shutil.copyfile(repo / "README.md", library / "README.md")


def seal(kit, core, freeze, staging, baseline):
    kit, core = kit.resolve(), core.resolve()
    repo = Path(__file__).resolve().parents[1]
    inputs = layers(kit, repo)
    with TemporaryDirectory(dir=kit) as temp:
        stage = Path(temp)
        copy_core(core, stage / "core", inputs)
        copy_method_suites(core, stage / "verification")
        copy_baseline(baseline, stage)
        copy_library(repo, stage / "library", staging or repo)
        shutil.copyfile(repo / "tools/replay.py", stage / "replay.py")
        shutil.copyfile(freeze, stage / "freeze.json")
        if staging is not None:
            shutil.copyfile(stage / "freeze.json", stage / "library" / audit.FREEZE)
        elif (stage / "freeze.json").read_bytes() != (
            stage / "library" / audit.FREEZE
        ).read_bytes():
            raise ValueError("Reviewed freeze differs from library freeze")
        shutil.copyfile(repo / "docs/qualification/offline.md", stage / "README.md")
        print(json.dumps(release(stage)))
        check_drafts(stage / "library", freeze.parent if staging is not None else None)
        groups(stage)
        for entry in stage.iterdir():
            entry.rename(kit / entry.name)
    (kit / "inventory.json").write_text(json.dumps(inventory(kit), indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kit", type=Path)
    parser.add_argument("core", type=Path)
    parser.add_argument("freeze", type=Path)
    parser.add_argument(
        "--staging", type=Path, help="read library.json and components from staging"
    )
    parser.add_argument(
        "--baseline", type=Path, required=True, help="previous sealed kit directory"
    )
    args = parser.parse_args()
    seal(args.kit, args.core, args.freeze, args.staging, args.baseline)
