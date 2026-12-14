"""Run a pinned module in a separately selected Python environment."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

_CHILD = r"""
import importlib.metadata
import importlib.util
import contextlib
import hashlib
import json
from pathlib import Path
import sys

payload = json.load(sys.stdin)
root = Path(sys.argv[1]).resolve()
entry = (root / payload["entry_file"]).resolve()
if not entry.is_relative_to(root):
    raise ValueError("entry file escapes the pinned run directory")
packages = payload["packages"]
installed = {}
for name, expected in packages.items():
    actual = importlib.metadata.version(name)
    if actual != expected:
        raise RuntimeError(f"{name} version mismatch: expected {expected}, found {actual}")
    installed[name] = actual
sys.path.insert(0, str(entry.parent))
spec = importlib.util.spec_from_file_location("_noema_pinned_component", entry)
if spec is None or spec.loader is None:
    raise RuntimeError("cannot load the pinned component entry")
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
with contextlib.redirect_stdout(sys.stderr):
    spec.loader.exec_module(module)
    function = getattr(module, payload["function"])
    result = function(payload["inputs"], payload["parameters"])
if not isinstance(result, dict):
    raise TypeError("component entry must return a JSON object")
json.dumps(result, allow_nan=False)
environment = {
    "python": sys.version.split()[0],
    "executable_sha256": hashlib.sha256(Path(sys.executable).read_bytes()).hexdigest(),
    "entry_sha256": hashlib.sha256(entry.read_bytes()).hexdigest(),
    "packages": installed,
}
json.dump({"result": result, "environment": environment}, sys.stdout, allow_nan=False)
"""


def _finite_json(value):
    try:
        json.dumps(value, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            "invocation inputs and parameters must be finite JSON values"
        ) from exc


def _bytes(value, name):
    if isinstance(value, bytes):
        return value
    raise ValueError(f"{name} must be digest-pinned bytes")


def _sha256(raw):
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _tool_map(tools):
    normalized = {}
    for name, executable in tools.items():
        if not isinstance(name, str) or not name or not isinstance(executable, str):
            raise ValueError("tools must map nonempty names to executable paths")
        path = Path(executable)
        if not path.is_absolute() or not path.is_file() or not os.access(path, os.X_OK):
            raise ValueError(
                f"pinned executable is unavailable: {name} at {executable}"
            )
        normalized[name] = str(path)
    return normalized


def run(inputs: dict, parameters: dict) -> dict:
    request = inputs.get("request")
    if not isinstance(request, dict):
        raise ValueError("inputs must contain a request object")
    # The component graph supplies defaults. A concrete invocation must be able
    # to select its own digest-pinned entry, resources, interpreter, and packages.
    settings = {**parameters, **request}
    required = {
        "python_executable",
        "entry_file",
        "entry_source",
        "entry_source_digest",
        "function",
        "packages",
    }
    if not required <= settings.keys():
        raise ValueError(f"request or parameters must include {sorted(required)}")
    executable = settings["python_executable"]
    if executable.startswith("profile:"):
        profile = executable.removeprefix("profile:")
        if not profile.isidentifier():
            raise ValueError("Invalid local runtime profile")
        root = Path(
            os.environ.get("NOEMA_RUNTIME", Path.home() / ".local/share/noema/runtime")
        )
        python = root / "env" / profile / "bin/python"
    else:
        python = Path(executable)
    if (
        not python.is_absolute()
        or not python.is_file()
        or not os.access(python, os.X_OK)
    ):
        raise ValueError(
            "python_executable must be an existing absolute executable path"
        )
    entry_file = settings["entry_file"]
    if (
        not isinstance(entry_file, str)
        or not entry_file
        or Path(entry_file).is_absolute()
        or ".." in Path(entry_file).parts
    ):
        raise ValueError(
            "entry_file must be a relative file in the staged resource tree"
        )
    function = settings["function"]
    if not isinstance(function, str) or not function.isidentifier():
        raise ValueError("function must be a Python identifier")
    packages = settings["packages"]
    if not isinstance(packages, dict) or not all(
        isinstance(name, str) and name and isinstance(version, str) and version
        for name, version in packages.items()
    ):
        raise ValueError(
            "packages must map distribution names to exact version strings"
        )
    tools = _tool_map(settings.get("tools", {}))
    request_inputs = request.get("child_inputs", {"request": request})
    if not isinstance(request_inputs, dict):
        raise ValueError("request.child_inputs must be a JSON object")
    arguments = {
        "entry_file": entry_file,
        "function": function,
        "packages": packages,
        "inputs": request_inputs,
        "parameters": request.get("component_parameters", {}),
    }
    if not isinstance(arguments["parameters"], dict):
        raise ValueError("component_parameters must be a JSON object")
    source = _bytes(settings["entry_source"], "entry_source")
    if settings["entry_source_digest"] != _sha256(source):
        raise ValueError("entry source does not match its declared SHA-256 digest")
    resources = settings.get("resources", {})
    if not isinstance(resources, dict) or not all(
        isinstance(name, str) for name in resources
    ):
        raise ValueError("resources must map relative paths to digest-pinned bytes")
    resource_digests = settings.get("resource_digests", {})
    if not isinstance(resource_digests, dict) or set(resource_digests) != set(
        resources
    ):
        raise ValueError("resource_digests must name every resource exactly once")
    checked_resources = {}
    for name, marker in resources.items():
        raw = _bytes(marker, f"resource {name!r}")
        if resource_digests[name] != _sha256(raw):
            raise ValueError(
                f"resource bytes do not match their declared digest: {name}"
            )
        checked_resources[name] = raw
    resources = checked_resources
    _finite_json(arguments)
    with TemporaryDirectory(prefix="noema-process-runner-") as temporary:
        root = Path(temporary).resolve()
        staged_entry = root / entry_file
        staged_entry.parent.mkdir(parents=True, exist_ok=True)
        staged_entry.write_bytes(source)
        for name, content in resources.items():
            relative = Path(name)
            if relative.is_absolute() or ".." in relative.parts or not relative.parts:
                raise ValueError(f"Resource path escapes the pinned run tree: {name}")
            target = (root / relative).resolve()
            if not target.is_relative_to(root) or target.exists():
                raise ValueError(f"Resource path escapes the pinned run tree: {name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        environment = {
            **os.environ,
            **{f"NOEMA_TOOL_{name.upper()}": path for name, path in tools.items()},
        }
        completed = subprocess.run(
            [str(python), "-I", "-c", _CHILD, str(root)],
            input=json.dumps(
                arguments, allow_nan=False, separators=(",", ":")
            ).encode(),
            capture_output=True,
            cwd=root,
            env=environment,
            check=False,
            timeout=settings.get("timeout_seconds", 3600),
        )
        if completed.returncode:
            raise RuntimeError(
                f"pinned Python component failed ({completed.returncode}): "
                + completed.stderr.decode("utf-8", "replace")[-8000:]
            )
        result = json.loads(
            completed.stdout,
            parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)),
        )
    result["environment"]["tools"] = {
        name: _sha256(Path(path).read_bytes()) for name, path in tools.items()
    }
    return {"result": result}
