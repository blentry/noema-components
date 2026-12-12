#!/usr/bin/python3
"""Collect OpenROAD, the SKY130hd platform and KLayout for Ubuntu 24.04 amd64.

Online, on the authoring host with GNU tar and ldd
    /usr/bin/python3 tools/offline_asic.py prepare KIT
Offline, with the native layer providing Yosys, Icarus, Tcl, Qt and Python 3.12
    /usr/bin/python3 KIT/asic/offline_asic.py rebuild KIT RUNTIME
    export NOEMA_ASIC_ROOT=/runtime/asic
"""

import argparse
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ARCHIVE = "openroad-sky130hd-amd64.tar.gz"
ORFS = "122fe36e0a435d654791eea9ac736360b24ab3b3"
OPENROAD = "7304ba78ade7cb9f78466c6d0231432d72dadd3b"
IMAGE = "openroad/orfs:26Q2-565-gadeb389e7"
LAYERS = {
    "install.tar.gz": "39f2eeb3f1a8f79ddfc17afd3b874ad97e2391361cf79fa9c2fccc2a5932c00f",
    "deps.tar.gz": "65588792a402ddbe53a7c53906e53b578ae28e509fc78a8f63e160a6160585da",
}
KLAYOUT = (
    "https://files.pythonhosted.org/packages/5f/ce/"
    "0081fdd1678ad4720848feac5e031f8931c62dc6bf16c6faed389f4f4792/"
    "klayout-0.30.14-cp312-cp312-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl"
)
WHEEL_SHA = "3bd3312596429e0ec8ee4be1f9b29d02e6664220cd19f87799720d23809ce595"
PLATFORM = [
    "cdl/sky130hd.cdl",
    "drc/sky130hd_drc.py",
    "lvs/sky130hd_lvs.py",
    "gds/sky130_fd_sc_hd.gds",
    "lef/sky130_fd_sc_hd.tlef",
    "lef/sky130_fd_sc_hd_merged.lef",
    "lib/sky130_fd_sc_hd__tt_025C_1v80.lib",
    "fastroute.tcl",
    "global_connect.tcl",
    "make_tracks.tcl",
    "pdn.tcl",
    "setRC.tcl",
    "tapcell.tcl",
    "sky130hd.lyt",
]
UTILITIES = ["def2stream.py", "klayout_drc.py", "klayout_lvs.py"]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(path, expected):
    if digest(path) != expected:
        raise ValueError(f"SHA-256 mismatch for {path}")


def fetch(path, url, expected=None):
    if path.is_file():
        if expected:
            verify(path, expected)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as temporary:
        download = Path(temporary) / path.name
        with (
            urllib.request.urlopen(url, timeout=120) as source,
            download.open("wb") as target,
        ):
            shutil.copyfileobj(source, target, 1024 * 1024)
        if expected:
            verify(download, expected)
        download.replace(path)


def collect_tools(cache, stage):
    for name, sha in LAYERS.items():
        url = f"https://registry-1.docker.io/v2/openroad/orfs/blobs/sha256:{sha}"
        if not (cache / name).exists():
            auth = "https://auth.docker.io/token?service=registry.docker.io&scope=repository:openroad/orfs:pull"
            with urllib.request.urlopen(auth, timeout=30) as reply:
                token = json.load(reply)["token"]
            url = urllib.request.Request(
                url, headers={"Authorization": "Bearer " + token}
            )
        fetch(cache / name, url, sha)
    fetch(cache / "klayout.whl", KLAYOUT, WHEEL_SHA)
    with zipfile.ZipFile(cache / "klayout.whl") as wheel:
        wheel.extractall(stage / "python")

    program = stage / "bin/openroad"
    program.parent.mkdir()
    with tarfile.open(cache / "install.tar.gz") as layer:
        binary = layer.extractfile(
            "OpenROAD-flow-scripts/tools/install/OpenROAD/bin/openroad"
        )
        with program.open("wb") as target:
            shutil.copyfileobj(binary, target)
    program.chmod(0o755)

    # Keep only the dynamic dependencies absent from the Ubuntu 24.04 base.
    with tempfile.TemporaryDirectory(dir=cache) as temporary:
        extracted = Path(temporary)
        ubuntu = "usr/lib/x86_64-linux-gnu"
        copyrights = ["libqt5charts5", "libpython3.10-minimal", "libyaml-cpp0.7"]
        subprocess.run(
            [
                "tar",
                "-xzf",
                cache / "deps.tar.gz",
                "-C",
                extracted,
                "--wildcards",
                "opt/or-tools/lib/*.so*",
                "opt/or-tools/share/doc/ortools/LICENSE",
                f"{ubuntu}/libQt5Charts.so*",
                f"{ubuntu}/libpython3.10.so*",
                f"{ubuntu}/libyaml-cpp.so*",
                *(f"usr/share/doc/{name}/copyright" for name in copyrights),
            ],
            check=True,
        )
        libraries = os.pathsep.join(
            [str(extracted / "opt/or-tools/lib"), str(extracted / ubuntu)]
        )
        output = subprocess.check_output(
            ["ldd", program],
            text=True,
            env={**os.environ, "LD_LIBRARY_PATH": libraries},
        )
        if "not found" in output:
            raise RuntimeError(output)
        (stage / "lib").mkdir()
        for line in output.splitlines():
            name, _, location = line.partition(" => ")
            path = Path(location.rsplit(" (", 1)[0])
            if path.is_relative_to(extracted):
                shutil.copyfile(path, stage / "lib" / name.strip())
        for name in copyrights:
            shutil.copyfile(
                extracted / f"usr/share/doc/{name}/copyright", stage / "licenses" / name
            )
        shutil.copyfile(
            extracted / "opt/or-tools/share/doc/ortools/LICENSE",
            stage / "licenses/OR-Tools",
        )


def collect_platform(cache, stage):
    github = "https://raw.githubusercontent.com/The-OpenROAD-Project"
    upstream = f"{github}/OpenROAD-flow-scripts/{ORFS}"
    files = {f"flow/platforms/sky130hd/{name}": f"sky130hd/{name}" for name in PLATFORM}
    # ORFS uses a symlink into sky130hs here. Store its target bytes in the kit.
    files["flow/platforms/sky130hs/rcx_patterns.rules"] = "sky130hd/rcx_patterns.rules"
    files.update({f"flow/util/{name}": f"util/{name}" for name in UTILITIES})
    files["LICENSE_BUILD_RUN_SCRIPTS"] = "licenses/ORFS"
    for source, relative in files.items():
        fetch(cache / source, f"{upstream}/{source}")
        target = stage / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(cache / source, target)
    fetch(cache / "LICENSE-OpenROAD", f"{github}/OpenROAD/{OPENROAD}/LICENSE")
    shutil.copyfile(cache / "LICENSE-OpenROAD", stage / "licenses/OpenROAD")
    # Pin the platform, decks, stream utilities and their two upstream licenses as one set.
    platform_files = {
        name: digest(stage / name) for name in [*files.values(), "licenses/OpenROAD"]
    }
    sha = hashlib.sha256(
        json.dumps(platform_files, sort_keys=True).encode()
    ).hexdigest()
    if sha != "b01c25ac74002453ff03f1b67f411ab315f86243fc42daecac9b26e5d41c35ab":
        raise ValueError("Unexpected SKY130hd or ORFS source content")
    for license_name in ("Apache-2.0", "GPL-3"):
        shutil.copyfile(
            Path("/usr/share/common-licenses") / license_name,
            stage / "licenses" / license_name,
        )


def inventory(root):
    return {
        str(p.relative_to(root)): digest(p)
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def prepare(kit, cache):
    kit.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=kit) as temporary:
        work = Path(temporary)
        stage = work / "files"
        (stage / "licenses").mkdir(parents=True)
        cache = cache or work / "downloads"
        collect_tools(cache, stage)
        collect_platform(cache, stage)
        files = inventory(stage)
        with (
            gzip.GzipFile(work / ARCHIVE, "wb", compresslevel=6, mtime=0) as stream,
            tarfile.open(fileobj=stream, mode="w") as archive,
        ):
            for name in files:
                info = tarfile.TarInfo(name)
                info.size = (stage / name).stat().st_size
                info.mode = 0o755 if name == "bin/openroad" else 0o644
                with (stage / name).open("rb") as source:
                    archive.addfile(info, source)
        manifest = {
            "archive": ARCHIVE,
            "sha256": digest(work / ARCHIVE),
            "files": files,
            "openroad": OPENROAD,
            "image": IMAGE,
            "layers": LAYERS,
            "orfs": ORFS,
            "klayout": KLAYOUT,
            "wheel_sha256": WHEEL_SHA,
        }
        (work / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        shutil.copyfile(__file__, work / "offline_asic.py")
        for name in (ARCHIVE, "offline_asic.py", "manifest.json"):
            (work / name).replace(kit / name)
    print(kit / ARCHIVE, manifest["sha256"])


def rebuild(kit, runtime):
    manifest = json.loads((kit / "manifest.json").read_text())
    verify(kit / ARCHIVE, manifest["sha256"])
    runtime.mkdir(parents=True, exist_ok=True)
    target = runtime / "asic"
    with tempfile.TemporaryDirectory(dir=runtime) as temporary:
        work = Path(temporary)
        stage = work / "files"
        with tarfile.open(kit / ARCHIVE, "r:gz") as archive:
            archive.extractall(stage, filter="data")
        if inventory(stage) != manifest["files"]:
            raise ValueError("Unexpected ASIC runtime inventory")
        shutil.copyfile(kit / "manifest.json", stage / "manifest.json")
        old = work / "previous"
        if target.exists():
            target.rename(old)
        try:
            stage.rename(target)
        except OSError:
            if old.exists():
                old.rename(target)
            raise
    print(target, manifest["sha256"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    collect = commands.add_parser("prepare")
    collect.add_argument("kit", type=Path)
    collect.add_argument("--cache", type=Path)
    install = commands.add_parser("rebuild")
    install.add_argument("kit", type=Path)
    install.add_argument("runtime", type=Path)
    args = parser.parse_args()
    kit = args.kit.resolve() / "asic"
    if args.action == "prepare":
        prepare(kit, args.cache.resolve() if args.cache else None)
    else:
        rebuild(kit, args.runtime.resolve())


if __name__ == "__main__":
    main()
