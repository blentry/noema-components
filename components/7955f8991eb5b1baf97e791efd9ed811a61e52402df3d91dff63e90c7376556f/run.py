"""Package a declared, standard-library Python source tree and run one JSON probe."""

import base64
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile


def digest(data):
    return "sha256:" + sha256(data).hexdigest()


def package(source):
    files = source.get("files")
    if (
        set(source) != {"entry", "origin", "license", "environment", "files", "digests"}
        or not isinstance(files, dict)
        or not isinstance(source["origin"], str) or not source["origin"].strip()
        or source["environment"] != {"python": sys.version.split()[0], "packages": {}}
        or source["entry"] != "__main__.py" or source["entry"] not in files
        or source["license"] not in files or source["license"] == source["entry"]
        or "manifest.json" in files
    ):
        raise ValueError("Expected one complete pure Python application with a license")
    for name, text in files.items():
        path = Path(name)
        if (not path.parts or path.is_absolute() or ".." in path.parts or path.as_posix() != name
                or "\\" in name or "\x00" in name or not isinstance(text, str)):
            raise ValueError(f"Invalid UTF-8 application member: {name}")
    if not files[source["license"]].strip() or not files["__main__.py"].strip():
        raise ValueError("Empty license or entry")
    if source["digests"] != {name: digest(text.encode()) for name, text in files.items()}:
        raise ValueError("Application members differ from their declared digests")
    manifest = {key: value for key, value in source.items() if key != "files"}
    members = {**files, "manifest.json": json.dumps(manifest, sort_keys=True, allow_nan=False)}
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for name, text in sorted(members.items()):
            # ZipInfo's fixed epoch avoids leaking the builder's file times into the bytes.
            archive.writestr(zipfile.ZipInfo(name), text.encode())
    return manifest, stream.getvalue()


def run(inputs, parameters):
    request = inputs["request"]
    if set(request) != {"filename", "probe"} or not re.fullmatch(r"[\w-]+\.pyz", request["filename"]):
        raise ValueError("Expected one .pyz filename and a JSON probe")
    manifest, content = package(inputs["source"])
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / request["filename"]
        path.write_bytes(content)
        child = subprocess.run(
            [sys.executable, "-I", "-S", "-B", path], cwd=directory, env={},
            input=json.dumps(request["probe"], allow_nan=False), text=True, capture_output=True,
            check=True, timeout=30,
        )
    return {"result": {
        "filename": request["filename"], "archive_base64": base64.b64encode(content).decode(),
        "digest": digest(content), "manifest": manifest, "observed": json.loads(child.stdout),
    }}
