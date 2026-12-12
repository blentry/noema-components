"""Prepare the USGS Linux release once, then install the pinned solver offline.

    python3 tools/offline_mf6.py prepare B
    python3 tools/offline_mf6.py rebuild B R

B and R are the kit and runtime roots. In the native sandbox use
MF6_EXE=/runtime/mf6/mf6.
"""

import argparse
import hashlib
import json
import shutil
import subprocess
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

ARCHIVE = "mf6.6.1_linux.zip"
MEMBER = "mf6.6.1_linux/bin/mf6"
URL = f"https://github.com/MODFLOW-ORG/modflow6/releases/download/6.6.1/{ARCHIVE}"
MANIFEST = {
    "archive": ARCHIVE,
    "url": URL,
    "sha256": "963d55389cf1bc3c994ccb71f54b5d202d194f7ae4d105ec3e4eca9d3a13e89f",
    "member": MEMBER,
    "files": {
        "mf6": "b0e4f30e0bde8ae19f7541e55edeed74bb98f7a6bb5b6ce4c2879a0d2b7c5961"
    },
}


def verify(path, expected):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"MODFLOW 6.6.1 SHA-256 mismatch for {path}")


def prepare(kit):
    kit.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=kit) as temporary:
        work = Path(temporary)
        archive = kit / ARCHIVE
        if archive.exists():
            verify(archive, MANIFEST["sha256"])
        else:
            subprocess.run(
                ["curl", "-fsSL", "--retry", "3", "-o", work / ARCHIVE, URL],
                check=True,
            )
            verify(work / ARCHIVE, MANIFEST["sha256"])
            (work / ARCHIVE).replace(archive)
        (work / "manifest.json").write_text(json.dumps(MANIFEST, indent=2) + "\n")
        shutil.copyfile(__file__, work / "offline_mf6.py")
        for name in ("offline_mf6.py", "manifest.json"):
            (work / name).replace(kit / name)
    print(archive, MANIFEST["sha256"])


def rebuild(kit, target):
    if json.loads((kit / "manifest.json").read_bytes()) != MANIFEST:
        raise ValueError("Unexpected MODFLOW 6.6.1 manifest")
    verify(kit / ARCHIVE, MANIFEST["sha256"])
    target.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target) as temporary:
        executable = Path(temporary) / "mf6"
        with (
            zipfile.ZipFile(kit / ARCHIVE) as archive,
            archive.open(MEMBER) as src,
            executable.open("wb") as dst,
        ):
            shutil.copyfileobj(src, dst)
        verify(executable, MANIFEST["files"]["mf6"])
        executable.chmod(0o755)
        subprocess.run([executable, "-v"], cwd=temporary, check=True)
        executable.replace(target / "mf6")
    print(target / "mf6", MANIFEST["files"]["mf6"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("prepare").add_argument("kit", type=Path)
    install = commands.add_parser("rebuild")
    install.add_argument("kit", type=Path)
    install.add_argument("runtime", type=Path)
    args = parser.parse_args()
    kit = args.kit.resolve() / "mf6"
    if args.action == "prepare":
        prepare(kit)
    else:
        rebuild(kit, args.runtime.resolve() / "mf6")


if __name__ == "__main__":
    main()
