"""Read local component contracts and order their exact revision dependencies."""

import json
import re
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from urllib.parse import quote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
AUTHORING = ROOT / "authoring"
BINDINGS = ROOT / "tools/bindings"
EFFECTS = ("pure", "read", "external")

# Device stages were revealed successively. Earlier authors did not see later drafts.
COHORTS = (
    ("motion-linear", "motion-design", "motion-verify"),
    ("motion-rotary",),
    ("motion-transmission",),
)


def cohort(key):
    return next((i for i, keys in enumerate(COHORTS, 1) if key in keys), 0)


def raw(value):
    return json.dumps(
        value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")
    ).encode()


def digest(data):
    return "sha256:" + sha256(data).hexdigest()


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    tmp.write_text(
        json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"
    )
    tmp.replace(path)


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate key: {key}")
        result[key] = value
    return result


def fields(obj, required, optional=()):
    if not isinstance(obj, dict):
        raise TypeError(f"Expected object with {required}")
    missing = set(required) - obj.keys()
    extra = obj.keys() - set(required) - set(optional)
    if missing or extra:
        raise ValueError(f"Missing fields {sorted(missing)}, unexpected fields {sorted(extra)}")


def strings(values):
    return all(isinstance(v, str) and v.strip() for v in values)


def names(values):
    return (
        isinstance(values, list) and values and strings(values) and len(set(values)) == len(values)
    )


def local_file(directory, name):
    path = directory / name
    if (
        Path(name).is_absolute()
        or ".." in Path(name).parts
        or Path(name).as_posix() != name
        or not path.is_file()
    ):
        raise ValueError(f"Missing or invalid local material {name} in {directory}")
    return path


@dataclass
class Study:
    directory: Path
    spec: dict
    cases: list

    def __post_init__(self):
        s = self.spec
        fields(
            s,
            (
                "key",
                "component",
                "version",
                "effect",
                "group",
                "title",
                "promise",
                "scope",
                "verification",
                "sources",
                "inputs",
                "outputs",
                "dependencies",
                "execution",
                "regression",
                "resources",
                "qualification",
                "decision",
                "compared",
            ),
            (
                "assertions",
                "calls",
                "imports",
                "exports",
                "delivery",
                "clarification",
                "transform",
                "environment",
                "license",
                "native_packages",
            ),
        )
        self.key = s["key"]
        self.component = s["component"]
        self.version = s["version"]
        self.effect = s["effect"]
        self.graph = self.component + ":" + self.version
        if (
            not all(
                re.fullmatch(r"[\w.-]+", x) and x not in (".", "..")
                for x in (self.key, s["group"], self.version)
            )
            or not strings(s[k] for k in ("title", "promise", "scope", "verification"))
            or not names(s["sources"])
        ):
            raise ValueError("Expected component identity, scope, claim and sources")
        self.inputs = {p["name"]: p["concept"] for p in s["inputs"]}
        self.inp = "request"
        self.input = self.inputs[self.inp]
        (primary,) = [p for p in s["outputs"] if "projectFrom" not in p]
        self.out, self.output = primary["name"], primary["concept"]
        self.dependencies = tuple(s["dependencies"])
        self.calls = s.get("calls", [])
        self.imports = s.get("imports", {})
        self.exports = s.get("exports", {})
        self.delivery = s.get("delivery", {})
        self.execution = s["execution"]
        self.qualification = s["qualification"]
        self.decision = s["decision"]
        fields(self.decision, ("author", "choice", "reason", "boundary", "evidence_limits"))
        if not strings(self.decision.values()) or not isinstance(s["compared"], list):
            raise ValueError("Expected a complete author decision and comparison list")
        for item in s["compared"]:
            fields(item, ("component", "graph"))
        self.compared = {(c["component"], c["graph"]) for c in s["compared"]}
        if (
            len(self.compared) != len(s["compared"])
            or (self.component, self.graph) in self.compared
        ):
            raise ValueError("Repeated comparison or self-comparison")
        iris = [self.component, self.input, self.output, self.decision["author"]]
        iris.extend(iri for pair in self.compared for iri in pair)
        if not all(urlsplit(iri).scheme for iri in iris):
            raise ValueError("Expected absolute IRIs")
        if not self.cases or len({case["id"] for case in self.cases}) != len(self.cases):
            raise ValueError("Empty or repeated cases")
        for case in self.cases:
            if (
                not case["basis"].strip()
                or not case["expected"]
                or not re.fullmatch(r"[\w.-]+", case["id"])
            ):
                raise ValueError("Missing case ID or independent reference")
            self.request(case)
        self.validate_workflow()

    def validate_workflow(self):
        e = self.execution
        used = set(self.imports)
        for group, item in self.delivery.items():
            fields(item, ("entry", "license", "function", "environment", "files", "dependencies"))
            if (
                not re.fullmatch(r"[\w.-]+", group)
                or not names(item["files"])
                or not {item["entry"], item["license"]} <= set(item["files"])
                or not isinstance(item["environment"], dict) or not item["environment"]
                or not item["function"].isidentifier()
                or not isinstance(item["dependencies"], dict)
            ):
                raise ValueError(f"Invalid delivery group: {group}")
            for name in item["files"]:
                local_file(self.directory, name)
            used.update(item["dependencies"])
        fields(self.spec["regression"], ("profile", "env"))
        if e["mode"] == "process":
            fields(
                e,
                ("mode", "runner", "python", "python_version", "packages", "commands", "options", "checkerEffect"),
                ("effect",),
            )
            used.add(e["runner"])
            if (self.inp, self.out) != ("request", "report"):
                raise ValueError("Process bindings require request and report ports")
            if not set(e["options"].values()) <= e["commands"].keys():
                raise ValueError("Option references an undeclared command")
            fields(self.qualification, ("axis", "effect", "comparison"), ("acquisition", "blobs"))
            self.job_effect = e.get("effect", self.effect)
            self.check_effect = e["checkerEffect"]
            self.oracle_effect = self.qualification["effect"]
        elif e["mode"] == "bound":
            fields(e, ("mode", "checker"))
            fields(self.qualification, ("axis", "checker"), ("blobs",))
            self.check_effect = e["checker"]["effect"]
            self.oracle_effect = self.qualification["checker"]["effect"]
            if self.imports or self.exports or self.spec["resources"]:
                raise ValueError("File-tree resources require process execution")
        else:
            raise ValueError(f"Unknown execution mode {e['mode']}")
        taken = {self.out, "job", "receipt", "waiting", "answer", "transformed"}
        if taken & self.inputs.keys() or "result" in self.inputs:
            raise ValueError("Input name conflicts with the execution bindings")
        taken.update(self.inputs)
        for call in self.calls:
            fields(call, ("as", "component", "prepare", "receive"))
            alias = call["as"]
            keys = {alias, alias + "-input", alias + "-report"}
            if (
                taken & keys
                or not alias.isidentifier()
                or call["receive"] not in ("value", "output")
            ):
                raise ValueError(f"Invalid call binding: {alias}")
            taken.update(keys)
            used.add(call["component"])
        if used != set(self.dependencies):
            raise ValueError(f"Dependencies and bindings differ: {used ^ set(self.dependencies)}")
        if "clarification" in self.spec:
            config = self.spec["clarification"]
            fields(
                config,
                (
                    "when",
                    "apply",
                    "question",
                    "case",
                    "answer",
                    "respondentRole",
                    "acceptanceBasis",
                    "onUnable",
                ),
            )
            fields(config["answer"], ("name", "concept"))
            if config["case"] not in {c["id"] for c in self.cases}:
                raise ValueError("Missing clarification case")
        for path, roles in self.spec["resources"].items():
            if not names(roles) or set(roles) - {"run", "check", "oracle"}:
                raise ValueError(f"Invalid material roles for {path}")
            local_file(self.directory, path)
        for group, paths in self.exports.items():
            if not names(paths):
                raise ValueError(f"Invalid export {group}")
            for name in paths:
                local_file(self.directory, name)

    def validate_effects(self, studies):
        effects = [self.check_effect, self.oracle_effect]
        if self.execution["mode"] == "process":
            runner = studies[self.execution["runner"]]
            if runner.effect != "delegated":
                raise ValueError("A process runner must declare delegated effect")
            effects.append(self.job_effect)
            effects.extend(studies[c["component"]].effect for c in self.calls)
            if "clarification" in self.spec:
                effects.append("external")
        elif self.effect == "delegated":
            if any(value not in EFFECTS[:2] for value in effects):
                raise ValueError("Delegated checks must have pure or read effect")
            return
        if self.effect not in EFFECTS or any(value not in EFFECTS for value in effects):
            raise ValueError("Expected a concrete execution and checker effect")
        if any(EFFECTS.index(value) > EFFECTS.index(self.effect) for value in effects):
            raise ValueError(f"Declared effect {self.effect} understates workflow effects {effects}")

    def resources(self, role):
        return {
            path: self.directory / path
            for path, roles in self.spec["resources"].items()
            if role in roles
        }

    def process_files(self, catalog):
        files = self.resources("run")
        for paths in self.exports.values():
            for name in paths:
                if name != "run.py":
                    files[name] = self.directory / name
        result = {f"{self.key}/{name}": path for name, path in files.items()}
        for key, groups in self.imports.items():
            upstream = catalog[key]
            if not names(groups) or set(groups) - upstream.exports.keys():
                raise ValueError(f"Undeclared export from {key}: {groups}")
            for group in groups:
                for name in upstream.exports[group]:
                    result[f"{key}/{name}"] = upstream.directory / name
        return result

    def case_id(self, case):
        return self.graph + "/case/" + quote(case["id"], safe="")

    def request(self, case):
        extras = case.get("inputs", {})
        if not isinstance(extras, dict) or extras.keys() != self.inputs.keys() - {self.inp}:
            raise ValueError(f"Case {case['id']} must supply each additional input exactly once")
        request = {**case["request"], **case.get("parameters", {})}
        for field, name in self.qualification.get("blobs", {}).items():
            checksum = digest(local_file(self.directory, name).read_bytes())
            if request[field] != checksum:
                raise ValueError(f"Case {case['id']} differs from {name}")
            request[field] = {"@id": "urn:noema:blob:" + checksum}
        return request

    def unreviewed(self, candidates):
        return sorted({(c["component"], c["graph"]) for c in candidates} - self.compared)


def load(keys=(), *, authoring=AUTHORING):
    schema_files = {
        "urn:noema:blob:" + digest(path.read_bytes()): path
        for path in [*Path(__file__).with_name("schemas").glob("*.json"),
                     *authoring.glob("*/*/schemas/*.json")]
    }
    declarations = {}
    graphs = set()
    for path in sorted(authoring.glob("*/*/spec.json")):
        spec = json.loads(path.read_bytes(), object_pairs_hook=unique)
        key = spec["key"]
        graph = spec["component"] + ":" + spec["version"]
        if key in declarations or graph in graphs:
            raise ValueError(f"Duplicate component key or revision: {key}, {graph}")
        declarations[key] = (path.parent, spec)
        graphs.add(graph)
    if not declarations:
        raise ValueError(f"No declarations in {authoring}")
    studies = {}
    pending = []

    def include(key):
        if key in studies:
            return studies[key]
        if key in pending:
            raise ValueError(f"Dependency cycle: {' -> '.join([*pending, key])}")
        if key not in declarations:
            raise ValueError(f"Missing declaration: {' -> '.join([*pending, key])}")
        folder, spec = declarations[key]
        pending.append(key)
        for dependency, expected in spec["dependencies"].items():
            if cohort(dependency) > cohort(key):
                raise ValueError(f"{key} depends on a later release: {dependency}")
            child = include(dependency)
            if child.graph != expected:
                raise ValueError(f"{key} needs {expected}, found {child.graph}")
        pending.pop()
        try:
            cases = json.loads((folder / "cases.json").read_bytes(), object_pairs_hook=unique)
            shared = {}
            for port in [*spec["inputs"], *spec["outputs"]]:
                schema = port["schema"]
                if schema.keys() == {"$ref"}:
                    ref = schema["$ref"]
                    if ref not in schema_files:
                        raise ValueError(f"Missing pinned schema for {port['name']}: {ref}")
                    shared[ref] = schema_files[ref]
                    port["schema"] = json.loads(shared[ref].read_bytes(), object_pairs_hook=unique)
                if not port["schema"].get("description", "").strip():
                    raise ValueError(f"Missing usage description for {port['name']}")
            study = Study(folder, spec, cases)
            study.schema_files = shared
            study.validate_effects(studies)
            study.process_files(studies)
            for delivery in study.delivery.values():
                for dep, group in delivery["dependencies"].items():
                    if group not in studies[dep].delivery:
                        raise ValueError(f"Undeclared delivery from {dep}: {group}")
        except (ValueError, OSError, KeyError, TypeError) as exc:
            raise ValueError(f"{folder}: {exc}") from exc
        studies[key] = study
        return study

    for key in sorted(keys or declarations, key=lambda k: (cohort(k), k)):
        include(key)
    return studies
