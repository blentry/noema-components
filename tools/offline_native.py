#!/usr/bin/python3
"""Build or use the Ubuntu 24.04 amd64 native layer.

On the authoring machine (system Python with python3-apt and bubblewrap):
    /usr/bin/python3 tools/offline_native.py pack KIT
On the offline host (Python, GNU tar, gzip and bubblewrap):
    python3 KIT/native/offline_native.py rebuild KIT RUNTIME
    python3 KIT/native/offline_native.py run KIT RUNTIME -- /usr/bin/python3 -V
"""

import argparse
import fcntl
import hashlib
import json
import os
import platform
import shutil
import subprocess
import tarfile
import tempfile
from contextlib import contextmanager
from pathlib import Path

ARCHIVE = "ubuntu-24.04-amd64.tar.gz"
AUTHORING = Path(__file__).resolve().parents[1] / "authoring"
FREEROUTING = "freerouting-cli-2.6.0-linux-x64.tar.gz"
FREEROUTING_SHA256 = "dafccebde17577c6752e755eaba40504a6b37df03842b57be8b1bc9d17132445"
JAVA = "usr/lib/jvm/java-17-openjdk-amd64"
LIB = "usr/lib/x86_64-linux-gnu"
PATH = "/usr/local/bin:/usr/bin:/usr/sbin:/bin:/sbin"
TOOLS = frozenset(
    [
        "bash",
        "dash",
        "coreutils",
        "diffutils",
        "findutils",
        "grep",
        "sed",
        "gawk",
        "tar",
        "gzip",
        "xz-utils",
        "bzip2",
        "unzip",
        "zstd",
        "file",
        "jq",
        "make",
        "iproute2",
        "procps",
        "libc-bin",
        "debianutils",
        "util-linux",
        "python-is-python3",
        "python3",
        "python3-minimal",
        "python3.12",
        "python3.12-minimal",
        "yosys",
        "yosys-abc",
        "iverilog",
        "nextpnr-ice40",
        "fpga-icestorm",
        "gmsh",
        "kicad",
        "fontconfig",
    ]
)
PACKAGES = TOOLS.union(
    [
        "base-files",
        "netbase",
        "python3.12-venv",
        "openjdk-17-jdk-headless",
        "openjdk-17-jre",
        "fpga-icestorm-chipdb",
        "kicad-footprints",
        "kicad-symbols",
        "kicad-templates",
        "fonts-dejavu-core",
        "tzdata",
        "libatomic1",
        "libgomp1",
        "libgfortran5",
        "libquadmath0",
        "libblas3",
        "liblapack3",
        "libumfpack6",
        "libgl1-mesa-dri",
        "libtk8.6",
        "libtcl8.6",
        "libqt5widgets5t64",
        "libqt5gui5t64",
        "libqt5core5t64",
        "libexpat1",
        "libbz2-1.0",
    ]
)
# Only package-owned runtime paths. Keep host accounts, local certificates,
# user profiles, generated caches and machine-specific settings out of the tar.
LIBRARIES = tuple(
    f"/usr/lib/{name}/"
    for name in [
        "x86_64-linux-gnu",
        "python3",
        "python3.12",
        "jvm",
        "locale",
        "tcltk",
        "file",
    ]
)
DATA = tuple(
    f"/usr/share/{name}/"
    for name in [
        "awk",
        "common-licenses",
        "file",
        "fontconfig",
        "fonts",
        "fpga-icestorm",
        "glib-2.0",
        "gtk-3.0",
        "kicad",
        "nextpnr",
        "opencascade",
        "python3",
        "python-wheels",
        "tcltk",
        "X11",
        "yosys",
        "zoneinfo",
        "ca-certificates/mozilla",
        "glvnd",
        "libdrm",
        "libthai",
    ]
)
CONFIG = (
    "/etc/fonts/",
    "/etc/java-17-openjdk/",
    "/etc/python3.12/",
    "/etc/ssl/openssl.cnf",
    "/etc/services",
    "/etc/protocols",
)
SANDBOX = [
    "bwrap",
    "--unshare-all",
    "--die-with-parent",
    "--new-session",
    "--clearenv",
    "--setenv",
    "PATH",
    PATH,
    "--setenv",
    "HOME",
    "/tmp",
    "--setenv",
    "LANG",
    "C.UTF-8",
    "--setenv",
    "TZ",
    "UTC",
]
MOUNTS = ["--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp", "--chdir", "/tmp"]


def digest(path, algorithm="sha256"):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, algorithm).hexdigest()


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def link(path, target):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.symlink_to(os.path.relpath(target, path.parent))


def installed_packages():
    import apt  # Only the build host needs the Ubuntu package database.

    cache = apt.Cache()
    pending = sorted(PACKAGES)
    selected = {}
    while pending:
        name = pending.pop()
        if name in selected:
            continue
        package = cache[name]
        if package.installed is None:
            raise RuntimeError(f"Missing build host package {name}")
        selected[name] = package
        for group in package.installed.get_dependencies("PreDepends", "Depends"):
            providers = [
                item.package.name
                for dependency in group.or_dependencies
                for item in dependency.installed_target_versions
            ]
            if not providers:
                raise RuntimeError(f"Unresolved dependency for {name}: {group}")
            pending.append(providers[0])
    return selected


def selected_file(package, path):
    if package in TOOLS and path.startswith(("/usr/bin/", "/usr/sbin/")):
        return True
    return path.startswith(
        (*LIBRARIES, *DATA, *CONFIG, "/usr/lib64/", "/usr/lib/libspnav.so")
    ) or path in {
        "/usr/lib/os-release",
        "/usr/share/misc/magic",
        "/usr/share/misc/magic.mgc",
    }


def install_packages(root):
    packages = installed_packages()
    # dpkg records package-provided /etc defaults using MD5.
    conffiles = subprocess.check_output(
        ["dpkg-query", "-W", "-f=${Conffiles}\n", *sorted(packages)], text=True
    )
    defaults = {}
    for line in conffiles.splitlines():
        if line.strip():
            name, checksum, *_ = line.split()
            defaults[name] = checksum

    versions = {}
    for name, package in sorted(packages.items()):
        count = 0
        for entry in package.installed_files:
            # Some dpkg lists still record files under the merged /usr aliases.
            filename = (
                "/usr" + entry
                if entry.startswith(("/bin/", "/lib/", "/sbin/"))
                else entry
            )
            if not selected_file(name, filename):
                continue
            source = Path(filename)
            if source.is_dir() and not source.is_symlink():
                continue
            target = root / filename.lstrip("/")
            target.parent.mkdir(parents=True, exist_ok=True)
            if source.is_symlink():
                dest = source.readlink()
                if dest.is_absolute():
                    link(target, root / dest.relative_to("/"))
                else:
                    target.symlink_to(dest)
            else:
                if filename.startswith("/etc/") and defaults.get(filename) != digest(
                    source, "md5"
                ):
                    raise RuntimeError(
                        f"Expected original dpkg configuration: {filename}"
                    )
                shutil.copyfile(source, target)
                target.chmod(0o755 if source.stat().st_mode & 0o111 else 0o644)
            count += 1
        if count:
            doc = Path("/usr/share/doc") / name
            license_file = doc / "copyright"
            if not license_file.is_file():
                license_file = doc / "LICENSE.md"
            dest = root / license_file.relative_to("/")
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(license_file, dest)
            versions[name] = {
                "version": package.installed.version,
                "arch": package.installed.architecture,
                "license": str(license_file),
                "files": count,
            }
    return versions


def configure(root):
    for directory in (
        "tmp",
        "proc",
        "dev",
        "run",
        "var/tmp",
        "var/cache/ldconfig",
        "kit",
        "runtime",
        "usr/local/bin",
        "etc/ssl/certs",
    ):
        (root / directory).mkdir(parents=True, exist_ok=True)
    for directory in ("bin", "sbin", "lib", "lib64"):
        link(root / directory, root / "usr" / directory)

    # Alternatives and generated symlinks have no package file list entry.
    for alias, target in {
        "usr/bin/java": f"{JAVA}/bin/java",
        "usr/bin/keytool": f"{JAVA}/bin/keytool",
        "usr/bin/awk": "usr/bin/gawk",
        "usr/bin/nawk": "usr/bin/gawk",
        "usr/bin/which": "usr/bin/which.debianutils",
        f"{LIB}/libblas.so.3": f"{LIB}/blas/libblas.so.3",
        f"{LIB}/liblapack.so.3": f"{LIB}/lapack/liblapack.so.3",
        "etc/os-release": "usr/lib/os-release",
        "etc/localtime": "usr/share/zoneinfo/Etc/UTC",
        "usr/lib/ssl/openssl.cnf": "etc/ssl/openssl.cnf",
        "usr/lib/ssl/certs": "etc/ssl/certs",
        "usr/lib/ssl/cert.pem": "etc/ssl/certs/ca-certificates.crt",
    }.items():
        link(root / alias, root / target)

    write(
        root / "etc/passwd",
        "root:x:0:0:root:/tmp:/bin/sh\nrunner:x:1000:1000:runner:/tmp:/bin/sh\n",
    )
    write(root / "etc/group", "root:x:0:\nrunner:x:1000:\n")
    write(root / "etc/hosts", "127.0.0.1 localhost\n::1 localhost\n")
    write(root / "etc/nsswitch.conf", "passwd: files\ngroup: files\nhosts: files\n")
    write(root / "etc/ld.so.conf", "/usr/lib/x86_64-linux-gnu\n")
    certificates = sorted((root / "usr/share/ca-certificates/mozilla").glob("*.crt"))
    write(
        root / "etc/ssl/certs/ca-certificates.crt",
        "".join(path.read_text() for path in certificates),
    )
    for conf in Path("/etc/fonts/conf.d").glob("*.conf"):
        source = root / conf.resolve().relative_to("/")
        dest = root / conf.relative_to("/")
        if source.is_file() and source.name == conf.name and not dest.is_symlink():
            link(dest, source)
    subprocess.run(
        ["glib-compile-schemas", root / "usr/share/glib-2.0/schemas"], check=True
    )
    subprocess.run(
        [*SANDBOX, "--bind", root, "/", *MOUNTS, "--", "/sbin/ldconfig.real"],
        check=True,
    )
    # The auxiliary cache contains build host inode numbers and timestamps.
    (root / "var/cache/ldconfig/aux-cache").unlink(missing_ok=True)


def check_links(root):
    # Some package links point at optional files outside the selected closure,
    # e.g. the machine's generated Java trust store.
    for path in root.rglob("*"):
        if path.is_symlink():
            target = path.resolve()
            if not target.is_relative_to(root):
                raise RuntimeError(f"Link outside native tree: {path}")
            if not target.exists():
                path.unlink()


def install_external(root):
    offline = AUTHORING / "building/offline"
    assets = json.loads((offline / "native-assets.json").read_text())
    for item in assets:
        if digest(offline / "native" / item["file"]) != item["sha256"]:
            raise ValueError(f"EnergyPlus digest mismatch: {item['file']}")
    by_name = {item["file"]: item for item in assets}
    installer = "EnergyPlus-26.2.0-Ubuntu24.04.run"
    legacy = "EnergyPlus-8.8.0-7c3bbe4830-Linux-x86_64.tar.gz"
    if set(by_name) != {installer, legacy}:
        raise ValueError("Unexpected EnergyPlus installation assets")
    # The Qt installer also creates a desktop shortcut. Its HOME is disposable.
    # The only persistent writable bind is the new /opt below the staging tree.
    opt = root / "opt"
    opt.mkdir()
    process = subprocess.run(
        [
            *SANDBOX,
            "--ro-bind",
            root,
            "/",
            *MOUNTS,
            "--dir",
            "/tmp/.local/share/applications",
            "--setenv",
            "QT_QPA_PLATFORM",
            "offscreen",
            "--ro-bind",
            offline / "native",
            "/kit",
            "--bind",
            opt,
            "/opt",
            "--",
            f"/kit/{installer}",
            "--root",
            "/opt/energyplus26",
            "--accept-licenses",
            "--confirm-command",
            "--no-default-installations",
            "install",
            "Auxiliary",
            "ExampleFiles",
            "WeatherData",
        ],
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    if process.returncode:
        raise RuntimeError(process.stdout)
    modern = opt / "energyplus26"
    for filename in (
        "components.xml",
        "network.xml",
        "InstallationLog.txt",
        "installer.dat",
        "maintenancetool",
        "maintenancetool.dat",
        "maintenancetool.ini",
    ):
        (modern / filename).unlink(missing_ok=True)
    shutil.rmtree(modern / "installerResources")
    old = opt / "energyplus88"
    old.mkdir()
    subprocess.run(
        [
            "tar",
            "--no-same-owner",
            "--strip-components=2",
            "-xzf",
            offline / "native" / legacy,
            "-C",
            old,
            "--wildcards",
            legacy.removesuffix(".tar.gz") + "/EnergyPlus-8-8-0/*",
        ],
        check=True,
    )

    router = AUTHORING / "electronics/offline" / FREEROUTING
    if digest(router) != FREEROUTING_SHA256:
        raise ValueError("FreeRouting digest mismatch")
    with tarfile.open(router) as tar:
        tar.extract("freerouting-cli", root / "usr/bin", filter="data")
    link(
        root / "usr/share/doc/freerouting-cli/LICENSE",
        root / "usr/share/common-licenses/GPL-3",
    )
    return [
        {
            **by_name[installer],
            "version": "26.2.0-4bd7a1f26f",
            "executable": "/opt/energyplus26/energyplus",
            "license": "/opt/energyplus26/LICENSE.txt",
        },
        {
            **by_name[legacy],
            "version": "8.8.0-7c3bbe4830",
            "executable": "/opt/energyplus88/energyplus",
            "license": "/opt/energyplus88/LICENSE.txt",
        },
        {
            "file": FREEROUTING,
            "version": "2.6.0",
            "sha256": FREEROUTING_SHA256,
            "executable": "/usr/bin/freerouting-cli",
            "license": "/usr/share/doc/freerouting-cli/LICENSE",
            "source": "https://github.com/freerouting/freerouting/releases/tag/v2.6.0",
        },
    ]


def smoke(root):
    subprocess.run(
        [
            *SANDBOX,
            "--ro-bind",
            root,
            "/",
            *MOUNTS,
            "--",
            "/bin/bash",
            "-ec",
            """
        ip -o link show | grep -F 'lo:'
        /usr/bin/python3 -I -c 'import sys, socket, venv, sqlite3, ssl, lzma, bz2, ctypes, pcbnew
assert sys.version_info[:3] == (3, 12, 3)
assert socket.if_nameindex() == [(1, "lo")]
print(sys.version, pcbnew.GetBuildVersion())'
        java -version
        printf 'class Check { public static void main(String[] args) { System.out.println("source-launch-ok"); } }' >/tmp/Check.java
        java /tmp/Check.java | grep -x source-launch-ok
        yosys -V
        iverilog -V >/dev/null
        vvp -V 2>&1 | grep 'runtime version'
        nextpnr-ice40 --version
        test -x /usr/bin/icepack
        test -x /usr/bin/freerouting-cli
        gmsh --version
        kicad-cli version
        /opt/energyplus26/energyplus --version | grep -F 26.2.0-4bd7a1f26f
        /opt/energyplus88/energyplus --version | grep -F 8.8.0-7c3bbe4830
        """,
        ],
        check=True,
    )


@contextmanager
def lock(directory, *, shared=False):
    if not shared:
        directory.mkdir(parents=True, exist_ok=True)
    fd = os.open(directory, os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_SH if shared else fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def pack(kit):
    if (
        platform.machine() != "x86_64"
        or platform.freedesktop_os_release()["VERSION_ID"] != "24.04"
    ):
        raise RuntimeError("Build on Ubuntu 24.04 x86_64")
    with tempfile.TemporaryDirectory(dir=kit) as work:
        staging = Path(work)
        root = staging / "root"
        root.mkdir()
        versions = install_packages(root)
        configure(root)
        external = install_external(root)
        check_links(root)
        for item in external:
            item["executable_sha256"] = digest(root / item["executable"].lstrip("/"))
        inventory = {
            "system": "Ubuntu 24.04 amd64",
            "packages": versions,
            "external": external,
        }
        write(
            root / "usr/share/noema/native.json",
            json.dumps(inventory, indent=2, sort_keys=True) + "\n",
        )
        smoke(root)
        archive = staging / ARCHIVE
        subprocess.run(
            [
                "tar",
                "--numeric-owner",
                "--owner=0",
                "--group=0",
                "--sort=name",
                "--mtime=@0",
                "-I",
                "gzip -n -2",
                "-cf",
                archive,
                "-C",
                root,
                ".",
            ],
            check=True,
        )
        manifest = {
            **inventory,
            "archive": ARCHIVE,
            "bytes": archive.stat().st_size,
            "sha256": digest(archive),
        }
        write(
            staging / "manifest.json",
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        )
        shutil.copyfile(__file__, staging / "offline_native.py")
        checksums = {
            ARCHIVE: manifest["sha256"],
            "offline_native.py": digest(staging / "offline_native.py"),
            "manifest.json": digest(staging / "manifest.json"),
        }
        write(
            staging / "SHA256SUMS",
            "".join(f"{checksum}  {name}\n" for name, checksum in checksums.items()),
        )
        for item in (*checksums, "SHA256SUMS"):
            (staging / item).replace(kit / item)
        print(kit / ARCHIVE, manifest["sha256"], flush=True)


def rebuild(kit, root):
    manifest = json.loads((kit / "manifest.json").read_text())
    archive = kit / ARCHIVE
    if (
        archive.stat().st_size != manifest["bytes"]
        or digest(archive) != manifest["sha256"]
    ):
        raise ValueError(f"SHA-256 mismatch for {archive}")
    with tempfile.TemporaryDirectory(dir=root) as temp:
        staging = Path(temp) / "new"
        previous = Path(temp) / "previous"
        staging.mkdir()
        previous.mkdir()
        subprocess.run(
            ["tar", "--no-same-owner", "-xzf", archive, "-C", staging], check=True
        )
        smoke(staging)
        # Switch only after verification. Delay removal of old directories until
        # every replacement succeeds, including on an offline reinstall.
        replaced = []
        try:
            for entry in sorted(staging.iterdir()):
                target = root / entry.name
                if target.is_symlink() or target.exists():
                    target.rename(previous / entry.name)
                entry.rename(target)
                replaced.append(target)
        except BaseException:
            for target in reversed(replaced):
                target.rename(staging / target.name)
            for old in previous.iterdir():
                old.rename(root / old.name)
            raise
    print(root, manifest["sha256"], flush=True)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    actions = parser.add_subparsers(dest="action", required=True)
    for action in ("pack", "rebuild", "run"):
        command = actions.add_parser(
            action, aliases=["prepare"] if action == "pack" else []
        )
        command.add_argument("kit", type=Path)
        if action != "pack":
            command.add_argument("runtime", type=Path)
        if action == "run":
            command.add_argument("command", nargs="+")
    args = parser.parse_args()
    kit = args.kit.resolve()
    if args.action in ("pack", "prepare"):
        with lock(kit / "native"):
            pack(kit / "native")
        return
    runtime = args.runtime.resolve()
    root = runtime / "native"
    if args.action == "rebuild":
        with lock(kit / "native", shared=True), lock(root):
            rebuild(kit / "native", root)
        return
    os.execvp(
        "bwrap",
        [
            *SANDBOX,
            "--ro-bind",
            root,
            "/",
            *MOUNTS,
            "--ro-bind",
            kit,
            "/kit",
            "--bind",
            runtime,
            "/runtime",
            "--ro-bind",
            root,
            "/runtime/native",
            "--",
            *args.command,
        ],
    )


if __name__ == "__main__":
    main()
