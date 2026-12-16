#!/usr/bin/python3
"""Prepare a Linux CPython 3.12.3 kit online, then rebuild from its wheels offline.

    /usr/bin/python3 -I tools/offline_python.py prepare B --core-source ../noema
    /usr/bin/python3 -I B/python/offline_python.py rebuild B R
    /usr/bin/python3 -I B/python/offline_python.py rebuild B R --profile core --core-source SOURCE

Prepare uses uv, python3-packaging, gcc and Python headers on the build host.
Rebuild needs only /usr/bin/python3 and its standard library. The shared
wheelhouse is filtered by each profile's exact version and SHA-256 lock.
The optional --core-source replaces only the runtime wheel and must carry
the same uv.lock. Use prepare for a new dependency lock.
"""

import argparse
import fcntl
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

PYTHON = "/usr/bin/python3"
PIP = "pip==25.3"
UV = "uv==0.11.28"
BUILD = (PIP, UV, "setuptools==80.9.0", "wheel==0.45.1", "cython==3.2.4")
DOMAIN = {
    "semantic": ("owlready2==0.51", "rdflib==7.6.0"),
    "mechanics": (
        "numpy==2.5.5",
        "scipy==1.18.1",
        "nutils==9.1",
        "matplotlib==3.10.8",
        "meshio==5.3.5",
    ),
    "grid": ("numpy==2.4.6", "scipy==1.18.1", "pandapower==3.5.6"),
    "gis": ("pyproj==3.8.0", "Fiona==1.10.1", "Shapely==2.1.2", "geographiclib==2.1"),
    "opf": ("numpy==1.26.4", "scipy==1.13.1", "PYPOWER==5.1.19"),
}
PROFILES = ("core", "building", *DOMAIN)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check(path, sha256):
    if digest(path) != sha256:
        raise ValueError(f"SHA-256 mismatch for {path}")


def resolve(source):
    """Read locked core releases and select one compatible PyPI wheel per pin."""
    from packaging.markers import Marker
    from packaging.tags import sys_tags
    from packaging.utils import parse_wheel_filename

    tags = {tag: rank for rank, tag in enumerate(sys_tags())}
    locks = {}
    artifacts = {}
    for profile, pins in {"core": (), "build": BUILD, **DOMAIN}.items():
        if profile == "core":
            args = [
                "export",
                "--project",
                source,
                "--frozen",
                "--offline",
                "--no-dev",
                "--no-emit-project",
            ]
        else:
            args = ["pip", "compile", "--python", PYTHON]
            if profile != "semantic":
                args.extend(["--only-binary", ":all:"])
            args.append("-")
        result = subprocess.check_output(
            ["uv", "--no-config", *args, "--format", "pylock.toml"],
            input="\n".join(pins),
            text=True,
        )
        locks[profile] = []
        for package in tomllib.loads(result)["packages"]:
            if "marker" in package and not Marker(package["marker"]).evaluate():
                continue
            name, version = package["name"], package["version"]
            pin = f"{name}=={version}"
            locks[profile].append(pin)
            if pin in artifacts:
                continue
            choices = {}
            for wheel in package.get("wheels", []):
                wheel_tags = parse_wheel_filename(wheel["url"].rsplit("/", 1)[1])[3]
                for tag in wheel_tags & tags.keys():
                    choices[tags[tag]] = wheel
            if choices:
                selected = choices[min(choices)]
            elif name == "owlready2":
                selected = package["sdist"]
            else:
                raise ValueError(f"No compatible wheel for {pin}")
            artifacts[pin] = {
                "file": selected["url"].rsplit("/", 1)[1],
                "url": selected["url"],
                "sha256": selected["hashes"]["sha256"],
            }
    return locks, artifacts


def fetch(directory, item):
    path = directory / item["file"]
    if path.exists():
        check(path, item["sha256"])
        return
    for attempt in range(3):
        try:
            with urlopen(item["url"], timeout=60) as response, path.open("wb") as output:
                shutil.copyfileobj(response, output)
            check(path, item["sha256"])
            return
        except (OSError, ValueError):
            path.unlink(missing_ok=True)
            if attempt == 2:
                raise


def acquire(directory, source, building, kit):
    from packaging.utils import canonicalize_name

    locks, artifacts = resolve(source)
    locks["building"] = []
    expected = set((building / "requirements.lock").read_text().splitlines())
    for item in json.loads((building / "wheel-index.json").read_text()):
        expected.remove(f"{item['name']}=={item['version']} --hash=sha256:{item['sha256']}")
        pin = f"{canonicalize_name(item['name'])}=={item['version']}"
        locks["building"].append(pin)
        filename = Path(item["file"]).name
        path = building / item["file"]
        check(path, item["sha256"])
        if pin in artifacts and artifacts[pin]["sha256"] != item["sha256"]:
            raise ValueError(f"Conflicting hashes for {pin}")
        shutil.copyfile(path, directory / filename)
        artifacts[pin] = {
            "file": filename,
            "sha256": item["sha256"],
            "origin": f"authoring/building/offline/{item['file']}",
            "url": item["origin"],
        }
    if expected:
        raise ValueError(f"Missing building wheels: {sorted(expected)}")

    # Preserve the compiled native wheel on a source-only refresh. Bind it
    # to the exact sdist and build inputs that produced it.
    manifest = kit / "manifest.json"
    if manifest.exists():
        previous = json.loads(manifest.read_text())
        if all(previous["wheels"].get(pin) == artifacts[pin] for pin in locks["build"]):
            for pin in locks["semantic"]:
                old = previous["wheels"].get(pin, {})
                if old.get("sdist") == artifacts[pin]:
                    path = kit / "wheels" / old["file"]
                    if path.is_file() and digest(path) == old["sha256"]:
                        artifacts[pin] = old
    for artifact in artifacts.values():
        path = kit / "wheels" / artifact["file"]
        if (directory / path.name).exists():
            continue
        if path.is_file() and digest(path) == artifact["sha256"]:
            shutil.copyfile(path, directory / path.name)
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda item: fetch(directory, item), artifacts.values()))
    return locks, artifacts


def lock_text(pins, artifacts):
    return "".join(
        f"{pin} --hash=sha256:{artifacts[pin]['sha256']}\n" for pin in sorted(set(pins))
    )


def unpack_uv(wheels, item, work):
    wheel = wheels / item["file"]
    check(wheel, item["sha256"])
    uv = work / "uv"
    with ZipFile(wheel) as archive:
        (entry,) = [name for name in archive.namelist() if name.endswith(".data/scripts/uv")]
        with archive.open(entry) as src, uv.open("wb") as dst:
            shutil.copyfileobj(src, dst)
    uv.chmod(0o755)
    return uv


def offline_env():
    return {
        "PATH": "/usr/bin:/bin",
        "LANG": "C.UTF-8",
        "PIP_CONFIG_FILE": os.devnull,
        "PIP_DISABLE_PIP_VERSION_CHECK": "1",
        "PIP_NO_CACHE_DIR": "1",
        "PIP_NO_INDEX": "1",
        "UV_NO_CACHE": "1",
        "UV_OFFLINE": "1",
        "UV_PYTHON_DOWNLOADS": "never",
        "SOURCE_DATE_EPOCH": "1704067200",
    }


def install(uv, wheels, lock, destination):
    env = offline_env()
    base = [uv, "--no-config", "--offline", "--no-cache", "--quiet"]
    # The same environment may be mounted under /runtime in the native root.
    subprocess.run(
        [*base, "venv", "--no-project", "--relocatable", "--python", PYTHON, destination],
        check=True,
        env=env,
    )
    python = destination / "bin/python"
    subprocess.run(
        [
            *base,
            "pip",
            "install",
            "--python",
            python,
            "--no-index",
            "--find-links",
            wheels,
            "--only-binary",
            ":all:",
            "--link-mode",
            "copy",
            "--require-hashes",
            "--strict",
            "-r",
            lock,
        ],
        check=True,
        env=env,
    )
    subprocess.run([python, "-I", "-B", "-m", "pip", "check"], check=True, env=env)
    return python


def build_wheel(python, source, target):
    target.mkdir()
    subprocess.run(
        [
            python,
            "-I",
            "-m",
            "pip",
            "wheel",
            "-q",
            "--no-deps",
            "--no-build-isolation",
            "--no-index",
            "--wheel-dir",
            target,
            source,
        ],
        check=True,
        env=offline_env(),
    )
    (wheel,) = target.glob("*.whl")
    return wheel


def build_core(python, source, work):
    # Setuptools writes egg-info and build directories. Use only a fresh snapshot.
    snapshot = work / "source"
    snapshot.mkdir()
    for name in ("pyproject.toml", "uv.lock", "MANIFEST.in", "README.md"):
        if (source / name).exists():
            shutil.copyfile(source / name, snapshot / name)
    shutil.copytree(
        source / "src/noema",
        snapshot / "src/noema",
        ignore=shutil.ignore_patterns("__pycache__", "*.py[cod]"),
    )
    wheel = build_wheel(python, snapshot, work / "core-dist")
    inputs = {}
    with ZipFile(wheel) as archive:
        for path in sorted((snapshot / "src/noema").rglob("*")):
            if path.is_file():
                name = path.relative_to(snapshot / "src").as_posix()
                if archive.read(name) != path.read_bytes():
                    raise ValueError(f"Wheel differs from source: {name}")
                inputs["src/" + name] = digest(path)
    for name in ("pyproject.toml", "uv.lock", "MANIFEST.in", "README.md"):
        if (snapshot / name).exists():
            inputs[name] = digest(snapshot / name)
    return wheel, inputs


def write_json(path, obj):
    path.write_text(json.dumps(obj, sort_keys=True, indent=2) + "\n")


def prepare(kit, source, building):
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        wheels = work / "wheels"
        wheels.mkdir()
        locks, artifacts = acquire(wheels, source, building, kit)
        lock_dir = work / "locks"
        lock_dir.mkdir()
        (lock_dir / "build.lock").write_text(lock_text(locks["build"], artifacts))
        uv = unpack_uv(wheels, artifacts[UV], work)
        python = install(uv, wheels, lock_dir / "build.lock", work / "build")
        (owl,) = [pin for pin in locks["semantic"] if pin.startswith("owlready2==")]
        sdist = artifacts[owl]
        archive = wheels / sdist["file"]
        if not archive.name.endswith(".whl"):
            built = build_wheel(python, archive, work / "owl-dist")
            if not built.name.endswith("-cp312-cp312-linux_x86_64.whl"):
                raise ValueError("Owlready2 optimized extension was not built")
            artifacts[owl] = {"file": built.name, "sha256": digest(built), "sdist": sdist}
            built.rename(wheels / built.name)
            archive.unlink()

        wheel, inputs = build_core(python, source, work)
        core_pin = "noema==" + wheel.name.split("-")[1]
        artifacts[core_pin] = {"file": wheel.name, "sha256": digest(wheel), "inputs": inputs}
        wheel.rename(wheels / wheel.name)
        locks["core"].extend([core_pin, UV])
        for profile in PROFILES:
            locks[profile].append(PIP)
            (lock_dir / f"{profile}.lock").write_text(lock_text(locks[profile], artifacts))

        manifest = {
            "target": "Ubuntu 24.04 x86_64 CPython 3.12.3",
            "python": PYTHON,
            "resolver": subprocess.check_output(["uv", "--version"], text=True).strip(),
            "core_export": "uv export --frozen --no-dev --no-emit-project",
            "core": core_pin,
            "building_lock_sha256": digest(building / "requirements.lock"),
            "requirements": DOMAIN,
            "profiles": locks,
            "wheels": artifacts,
        }
        write_json(work / "manifest.json", manifest)
        shutil.copyfile(work / "source/uv.lock", work / "uv.lock")
        shutil.copyfile(__file__, work / "offline_python.py")
        contents = [work / name for name in ("offline_python.py", "uv.lock", "manifest.json")]
        contents.extend(sorted(lock_dir.iterdir()))
        contents.extend(sorted(wheels.iterdir()))
        sums = work / "SHA256SUMS"
        sums.write_text("".join(f"{digest(path)}  {path.relative_to(work)}\n" for path in contents))
        for path in [*contents, sums]:
            dest = kit / path.relative_to(work)
            dest.parent.mkdir(exist_ok=True)
            if dest.exists() and digest(dest) == digest(path):
                continue
            # Never truncate a live wheel or script on a failed copy.
            with tempfile.TemporaryDirectory(dir=kit) as staging:
                staged = Path(staging) / dest.name
                shutil.copyfile(path, staged)
                staged.replace(dest)
        for old in (kit / "wheels").glob("*.whl"):
            if not (wheels / old.name).exists():
                old.unlink()
        print(f"{kit}: {len(artifacts)} wheels, {len(PROFILES)} profiles", flush=True)


def verify(kit):
    covered = {}
    for line in (kit / "SHA256SUMS").read_text().splitlines():
        sha256, name = line.split("  ", 1)
        if name in covered or Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError(f"Invalid checksum entry {name}")
        check(kit / name, sha256)
        covered[name] = sha256
    manifest = json.loads((kit / "manifest.json").read_text())
    profiles = manifest["profiles"]
    wheels = manifest["wheels"]
    if (
        profiles.keys() != {*PROFILES, "build"}
        or manifest["core"] not in profiles["core"]
        or not set(BUILD) <= set(profiles["build"])
        or not {PIP, UV} <= set(profiles["core"])
        or {pin for pins in profiles.values() for pin in pins} != wheels.keys()
        or wheels[manifest["core"]]["inputs"]["uv.lock"] != covered["uv.lock"]
    ):
        raise ValueError("Inconsistent Python profile manifest")
    expected = {"manifest.json", "offline_python.py", "uv.lock"}
    for profile, pins in profiles.items():
        lock = f"locks/{profile}.lock"
        expected.add(lock)
        if not pins or (kit / lock).read_text() != lock_text(pins, wheels):
            raise ValueError(f"Unexpected Python lock: {profile}")
    for wheel in wheels.values():
        path = "wheels/" + wheel["file"]
        if path in expected or covered.get(path) != wheel["sha256"]:
            raise ValueError(f"Inconsistent wheel checksum: {path}")
        expected.add(path)
    if covered.keys() != expected:
        raise ValueError("Incomplete Python kit checksums")
    return manifest


def rebuild(kit, runtime, profiles, source):
    manifest = verify(kit)
    wheels = kit / "wheels"
    env = runtime / "env"
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        uv = unpack_uv(wheels, manifest["wheels"][UV], work)
        locks = {name: kit / "locks" / f"{name}.lock" for name in profiles}
        core = manifest["wheels"][manifest["core"]]
        if source:
            if "core" not in profiles:
                raise ValueError("--core-source requires the core profile")
            check(source / "uv.lock", core["inputs"]["uv.lock"])
            build = install(uv, wheels, kit / "locks/build.lock", work / "build")
            wheel, inputs = build_core(build, source, work)
            core = {"file": wheel.name, "sha256": digest(wheel), "inputs": inputs}
            lock = work / "core.lock"
            lock.write_text(
                "".join(
                    line
                    for line in locks["core"].read_text().splitlines(keepends=True)
                    if not line.startswith("noema==")
                )
                + f"noema @ {wheel.as_uri()} --hash=sha256:{core['sha256']}\n"
            )
            locks["core"] = lock

        for name, lock in locks.items():
            destination = env / name
            with tempfile.TemporaryDirectory(dir=env) as staging:
                old = Path(staging) / "previous"
                fresh = Path(staging) / name
                install(uv, wheels, lock, fresh)
                receipt = {"profile": name, "manifest": digest(kit / "manifest.json")}
                if name == "core":
                    receipt["wheel"] = core
                write_json(fresh / "offline.json", receipt)
                if destination.exists():
                    if not (destination / "pyvenv.cfg").is_file():
                        raise ValueError(f"Expected a virtual environment: {destination}")
                    destination.rename(old)
                try:
                    fresh.rename(destination)
                except BaseException:
                    if old.exists():
                        old.rename(destination)
                    raise
            print(f"{name}: {destination / 'bin/python'}", flush=True)


@contextmanager
def directory_lock(directory, *, shared=False):
    if not shared:
        directory.mkdir(parents=True, exist_ok=True)
    fd = os.open(directory, os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_SH if shared else fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    prepare_parser = commands.add_parser("prepare", help="collect wheels, build and pin core")
    prepare_parser.add_argument("bundle", type=Path)
    repo = Path(__file__).resolve().parents[1]
    prepare_parser.add_argument("--core-source", type=Path, default=repo.parent / "noema")
    prepare_parser.add_argument(
        "--building", type=Path, default=repo / "authoring/building/offline"
    )
    rebuild_parser = commands.add_parser("rebuild", help="install only from the verified kit")
    rebuild_parser.add_argument("bundle", type=Path)
    rebuild_parser.add_argument("runtime", type=Path)
    rebuild_parser.add_argument(
        "--core-source", type=Path, help="build a fresh wheel with the same uv.lock"
    )
    rebuild_parser.add_argument("--profile", action="append", choices=PROFILES)
    args = parser.parse_args()
    if (
        sys.implementation.name != "cpython"
        or sys.version_info[:3] != (3, 12, 3)
        or sys.platform != "linux"
        or os.uname().machine != "x86_64"
    ):
        parser.error("expected CPython 3.12.3 on Linux x86_64")
    kit = args.bundle.resolve() / "python"
    if args.command == "prepare":
        with directory_lock(kit):
            prepare(kit, args.core_source.resolve(), args.building.resolve())
    else:
        runtime = args.runtime.resolve()
        with directory_lock(kit, shared=True), directory_lock(runtime / "env"):
            rebuild(kit, runtime, args.profile or PROFILES, args.core_source)


if __name__ == "__main__":
    main()
