"""Finish a prepared kit using the published library and reviewed freeze."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path

from replay import groups, inventory


def seal(kit, core, freeze):
    repo = Path(__file__).resolve().parents[1]
    metadata = json.loads((kit / "python/manifest.json").read_bytes())
    for name, digest in metadata["wheels"][metadata["core"]]["inputs"].items():
        source = core / name
        if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Core has changed: {name}")
        dest = kit / "core" / name
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(source, dest)
    library = kit / "library"
    library.mkdir()
    shutil.copyfile(repo / "library.json", library / "library.json")
    for part in ("components", "authoring", "tools/bindings", "tools/campaign"):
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
    shutil.copyfile(repo / "tools/verify_publication.py", library / "tools/verify_publication.py")
    shutil.copyfile(repo / "tools/replay.py", kit / "replay.py")
    shutil.copyfile(freeze, kit / "freeze.json")
    shutil.copytree(repo / "docs", library / "docs")
    shutil.copyfile(repo / "README.md", library / "README.md")
    shutil.copyfile(repo / "docs/qualification/offline.md", kit / "README.md")
    groups(kit)
    (kit / "inventory.json").write_text(json.dumps(inventory(kit), indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kit", type=Path)
    parser.add_argument("core", type=Path)
    parser.add_argument("freeze", type=Path)
    args = parser.parse_args()
    seal(args.kit, args.core, args.freeze)
