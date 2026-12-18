"""Ordinary Python calls to the published held-input functions and local code."""

import hashlib
import json
import os
import platform
import runpy
import sys
from importlib.metadata import distribution
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4

_NUMERICAL_ENV = (
    "OMP_",
    "MKL_",
    "OPENBLAS_",
    "BLIS_",
    "NPY_",
    "NUMPY_",
    "SCIPY_",
    "PYTHONHASHSEED",
)


def _bytes_digest(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _encode(value):
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode()


def _digest(value):
    return _bytes_digest(_encode(value))


def _published(library, entries, component_id):
    matches = [entry for entry in entries if entry["id"] == component_id]
    if len(matches) != 1:
        raise ValueError(f"Expected one published revision of {component_id}")
    entry = matches[0]
    path = library / entry["path"]
    raw = path.read_bytes()
    if _bytes_digest(raw) != entry["package_digest"]:
        raise ValueError(f"Package digest mismatch: {component_id}")
    definition = json.loads(raw)
    assets = definition.pop("assets")
    revision = definition.pop("revision")
    if (
        definition["id"] != component_id
        or assets != entry["assets"]
        or revision != entry["revision"]
        or revision != _digest({"definition": definition, "assets": assets})
    ):
        raise ValueError(f"Revision mismatch: {component_id}")
    return path.parent, entry, definition["dependencies"]


def _runtime():
    packages = {}
    for name in ("numpy", "scipy"):
        package = distribution(name)
        packages[name] = (package.version, _digest(package.read_text("RECORD")))
    return _digest(
        {
            "python": sys.version,
            "executable": _bytes_digest(Path(sys.executable).read_bytes()),
            "platform": platform.platform(),
            "packages": packages,
        }
    )


def _cached(path, key):
    try:
        data = json.loads(path.read_bytes())
        if not isinstance(data, dict):
            return None
        checksum = data.pop("checksum")
        if data["key"] == key and _digest(data) == checksum:
            return data["event"], data["value"]
    except (FileNotFoundError, KeyError, ValueError):
        pass
    return None


def _save(path, key, event, value):
    record = {"key": key, "event": event, "value": value}
    record["checksum"] = _digest(record)
    with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temp.write(_encode(record))
    Path(temp.name).replace(path)


class Direct:
    def __init__(self, library: Path, files: dict, cache: Path):
        entries = json.loads((library / "library.json").read_bytes())["entries"]
        self.library, self.entries = library, entries
        self.transition, transition, _ = _published(
            library, entries, "urn:noema:component:held-linear-transition"
        )
        self.sequence, sequence, dependencies = _published(
            library, entries, "urn:noema:study:held-sequence"
        )
        if dependencies["transition"] != {k: transition[k] for k in ("id", "revision")}:
            raise ValueError("Sequence requires a different transition revision")
        self.published = {self.transition: transition, self.sequence: sequence}
        self.files = files
        self.cache = cache / "direct"
        self.cache.mkdir(parents=True, exist_ok=True)
        self.runtime = _runtime()
        self.events = []

    def _program(self, folder, filename, function):
        entry = self.published.get(folder)
        if entry:
            names = [filename]
            if folder == self.transition and filename == "run.py":
                names.append("resources/transition.py")
        else:
            # A local method directory supplies its own code and resource files.
            names = [
                path.relative_to(folder).as_posix()
                for path in folder.rglob("*")
                if path.is_file()
                and path.suffix != ".pyc"
                and "__pycache__" not in path.parts
                and self.cache not in path.parents
            ]
            if filename not in names:
                raise FileNotFoundError(folder / filename)
        assets = {name: _bytes_digest((folder / name).read_bytes()) for name in names}
        if entry:
            for name, digest in assets.items():
                if entry["assets"].get(name) != digest:
                    raise ValueError(f"Asset digest mismatch: {name}")
        return _digest(
            {
                "file": filename,
                "function": function,
                "assets": assets,
                "runtime": self.runtime,
                "revision": entry["revision"] if entry else None,
                "environment": {
                    k: v for k, v in os.environ.items() if k.startswith(_NUMERICAL_ENV)
                },
            }
        )

    def run(
        self,
        folder: Path,
        filename: str,
        function: str,
        values: dict,
        parameters: dict,
        *,
        source="fixture",
    ):
        """Call an original Python function. Local folders are self-contained inputs."""
        entry = self.published.get(folder)
        name = entry["id"].rsplit(":", 1)[-1] if entry else folder.name
        program = self._program(folder, filename, function)
        inputs = _digest({"values": values, "parameters": parameters, "source": source})
        key = _digest({"program": program, "inputs": inputs})
        path = self.cache / (key.removeprefix("sha256:") + ".json")
        hit = _cached(path, key)
        event = uuid4().hex
        row = {
            "step": f"{name}/{filename}:{function}",
            "reused": hit is not None,
            "source_event": event,
            "event": event,
            "program": program,
            "inputs": inputs,
        }
        if hit is None:
            try:
                call = runpy.run_path(str(folder / filename))[function]
                result = call(values, parameters)
            except Exception as error:
                failure = {"exception": type(error).__name__, "message": str(error)}
                self.events.append({**row, "result": _digest(failure)})
                raise
            _save(path, key, event, result)
        else:
            row["source_event"], result = hit
        self.events.append({**row, "result": _digest(result)})
        return result

    def _check(self, folder, filename, values, parameters, source):
        result = self.run(folder, filename, "check", values, parameters, source=source)
        if result is not True:
            raise ValueError(f"{self.events[-1]['step']} check failed")

    def trajectory(self, model, sequence, *, source="fixture"):
        request = {"request": model}
        transition = self.run(
            self.transition, "run.py", "run", request, {}, source=source
        )
        self._check(
            self.transition, "check.py", transition, {"inputs": request}, source
        )
        propagation = {"report": {"value": transition["result"]}, "sequence": sequence}
        result = self.run(
            self.sequence, "propagate.py", "run", propagation, {}, source=source
        )
        self._check(
            self.sequence, "check_sequence.py", {**propagation, **result}, {}, source
        )
        joint = {**request, "sequence": sequence, **result}
        self._check(self.sequence, "check_joint.py", joint, {}, source)
        return result["trajectory"]

    def limits(self, trajectory, policy, *, source="fixture"):
        folder = self.files["limits"]
        values = {"trajectory": trajectory, "policy": policy}
        report = self.run(folder, "run.py", "run", values, {}, source=source)["report"]
        self._check(folder, "check.py", {**values, "report": report}, {}, source)
        return report

    def compare(self, request, *, source="fixture"):
        """Compare a settled EngineeringStudyRequest using the published functions."""
        study, study_entry, dependencies = _published(
            self.library, self.entries, "urn:noema:component:engineering-study"
        )
        trace, trace_entry, _ = _published(
            self.library,
            self.entries,
            "urn:noema:component:requirements-to-verification-matrix",
        )
        if dependencies["requirements-trace"] != {
            k: trace_entry[k] for k in ("id", "revision")
        }:
            raise ValueError("Study requires a different requirements-trace revision")
        self.published.update({study: study_entry, trace: trace_entry})

        supplied = {"request": request}
        clarity = self.run(study, "prepare.py", "clarity", supplied, {}, source=source)
        if clarity["waiting"]:
            raise ValueError("Engineering study requires clarification")
        prepared = self.run(study, "prepare.py", "run", supplied, {}, source=source)
        traced = self.run(trace, "run.py", "run", prepared, {}, source=source)
        self._check(trace, "oracle.py", {**prepared, **traced}, {}, source)

        inputs = {**supplied, "matrix": traced["verification_matrix"]}
        solved = self.run(study, "run.py", "run", inputs, {}, source=source)
        self._check(
            study, "check.py", {**supplied, **solved}, {"inputs": supplied}, source
        )
        return solved["result"]
