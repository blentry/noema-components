"""Check every byte against the input, then independently execute only the archive."""

import base64
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile


def check(outputs, parameters):
    try:
        source = parameters["inputs"]["source"]
        request = parameters["inputs"]["request"]
        result = outputs["result"]
        manifest = result["manifest"]
        data = base64.b64decode(result["archive_base64"], validate=True)
        if (result["filename"] != request["filename"]
                or "sha256:" + sha256(data).hexdigest() != result["digest"]
                or manifest != {key: val for key, val in source.items() if key != "files"}
                or manifest["entry"] != "__main__.py"
                or not source["files"][manifest["license"]].strip()
                or manifest["environment"] != {"python": "3.12.3", "packages": {}}):
            return False
        with TemporaryDirectory() as root:
            path = Path(root) / "verify.pyz"
            path.write_bytes(data)
            with ZipFile(path) as package:
                if package.namelist() != sorted([*source["files"], "manifest.json"]):
                    return False
                if json.loads(package.read("manifest.json")) != manifest:
                    return False
                for name, text in source["files"].items():
                    raw = package.read(name)
                    if raw != text.encode() or "sha256:" + sha256(raw).hexdigest() != manifest["digests"][name]:
                        return False
            trial = subprocess.run(
                ["/usr/bin/python3", "-I", "-S", "-B", path], env={}, cwd=root,
                input=json.dumps(request["probe"], allow_nan=False), text=True, capture_output=True,
                check=True, timeout=30,
            )
        return json.dumps(json.loads(trial.stdout), sort_keys=True, allow_nan=False) == json.dumps(
            result["observed"], sort_keys=True, allow_nan=False
        )
    except (AttributeError, KeyError, TypeError, OSError, ValueError, BadZipFile, subprocess.SubprocessError):
        return False
