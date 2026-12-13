"""Audit a frozen publication and its evidence without loading component code."""

import argparse
import ast
import json
import re
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path
from urllib.parse import quote, urlsplit

N = "https://w3id.org/noema/"
PROV = "http://www.w3.org/ns/prov#"
RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
XSD = "http://www.w3.org/2001/XMLSchema#"
BLOB = "urn:noema:blob:sha256:"
DCT = "http://purl.org/dc/terms/"
FREEZE = "docs/qualification/freeze.json"
UNPINNED = object()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate {key}")
        result[key] = value
    return result


def invalid(value):
    raise ValueError(f"invalid JSON number {value}")


def decode(data):
    return json.loads(data, object_pairs_hook=unique, parse_constant=invalid)


def raw(value):
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).encode()


def digest(data):
    return "sha256:" + sha256(data).hexdigest()


def index_digest(record):
    # Admission hashes use the pretty-printed library format, not the case format.
    text = json.dumps(record, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
    return digest((text + "\n").encode())


def admission(row, spec):
    name = row["graph"]
    record = row.get("admission")
    decision = spec["decision"]
    require(
        isinstance(record, dict)
        and set(decision) == {"author", "choice", "reason", "boundary", "evidence_limits"}
        and all(isinstance(v, str) and v.strip() for v in decision.values())
        and urlsplit(decision["author"]).scheme
        and decision["choice"]
        in {"create", "revise", "refine", "compose", "replace", "complement"},
        f"missing or invalid admission {name}",
    )
    candidates = record["reuse_candidates"]
    compared = {(c["component"], c["graph"]) for c in spec["compared"]}
    require(
        isinstance(candidates, list)
        and all(
            c["graph"] != name and (c["component"], c["graph"]) in compared for c in candidates
        ),
        f"unreviewed candidate {name}",
    )
    pin = {"graph": name, "digest": row["digest"]}
    review = index_digest({**pin, "reuse_candidates": candidates})
    expected = {"review": review, "reuse_candidates": candidates, "decision": decision}
    expected["digest"] = index_digest({**pin, **expected})
    require(record == expected, f"admission differs from review or decision {name}")


def read(root, name, expected=UNPINNED):
    path = root / name
    require(
        path.resolve() == root.resolve() / name and not Path(name).is_absolute() and path.is_file(),
        f"invalid file {path}",
    )
    data = path.read_bytes()
    if expected is not UNPINNED:
        require(digest(data) == expected, f"byte digest mismatch {path}")
    return data


def inventory(root, expected):
    require(root.is_dir() and not root.is_symlink(), f"invalid directory {root}")
    files = set()
    for path in root.rglob("*"):
        require(not path.is_symlink(), f"unexpected link {path}")
        if not path.is_dir():
            files.add(path.relative_to(root).as_posix())
    require(files == expected, f"{root} inventory mismatch {sorted(files ^ expected)[:5]}")


class Graph:
    def __init__(self, data, row):
        self.name = row["graph"]
        self.digest = row["digest"]
        (document,) = decode(data)
        require(document["@id"] == self.name, f"wrong graph {self.name}")
        self.nodes = unique((n.pop("@id"), n) for n in document["@graph"])

    def values(self, node, key, kind="@id"):
        prop = key if ":" in key else N + key
        objects = self.nodes[node].get(prop, [])
        if kind == "@id":
            return {obj["@id"] for obj in objects}
        for obj in objects:
            require(obj.get("@type") == kind and "@language" not in obj, f"{node} {key} datatype")
        return {obj["@value"] for obj in objects}

    def one(self, node, key, kind="@id"):
        values = self.values(node, key, kind)
        require(len(values) == 1, f"{node} requires one {key}")
        return next(iter(values))

    def literal(self, node, key):
        return self.one(node, key, None)

    def expect(self, node, **fields):
        for key, expected in fields.items():
            if key == "type":
                key = RDF + "type"
            if isinstance(expected, set):
                actual = self.values(node, key)
            elif isinstance(expected, bool):
                actual = self.one(node, key, XSD + "boolean")
                expected = str(expected).lower()
            elif isinstance(expected, int):
                actual = self.one(node, key, XSD + "integer")
                expected = str(expected)
            else:
                actual = self.literal(node, key)
            require(actual == expected, f"{node} {key} mismatch")

    def typed(self, kind):
        return {node for node in self.nodes if N + kind in self.values(node, RDF + "type")}

    def declaration(self):
        return {
            node: {p: sorted(map(raw, terms)) for p, terms in properties.items()}
            for node, properties in self.nodes.items()
        }


def blob_refs(value):
    if isinstance(value, str) and value.startswith(BLOB):
        yield value.removeprefix("urn:noema:blob:")
    elif isinstance(value, (dict, list)):
        for item in value.values() if isinstance(value, dict) else value:
            yield from blob_refs(item)
        if isinstance(value, dict) and value.get("@type") == RDF + "JSON":
            yield from blob_refs(decode(value["@value"]))


def declarations(root, frozen):
    authoring = root / "authoring"
    documents = [
        (p.parent, decode(read(p.parent, p.name))) for p in sorted(authoring.glob("*/*/spec.json"))
    ]
    folders = unique((spec["key"], folder) for folder, spec in documents)
    require(folders and folders.keys() == frozen.keys(), "authoring differs from freeze")
    require(
        {p.parent for p in authoring.glob("*/*/cases.json")} == set(folders.values()),
        "unpaired spec.json and cases.json",
    )
    specs = {}
    for folder, spec in documents:
        key = spec["key"]
        item = frozen[key]
        require(
            re.fullmatch(r"[\w.-]+", key)
            and key not in {".", ".."}
            and re.fullmatch(r"[\w.-]+", spec["version"])
            and spec["version"] not in {".", ".."}
            and urlsplit(spec["component"]).scheme
            and re.fullmatch(r"[\w.-]+", spec["group"])
            and spec["group"] not in {".", ".."}
            and item["revision"] == spec["component"] + ":" + spec["version"]
            and item["scope"] == spec["scope"]
            and spec["sources"]
            and raw(item["sources"]) == raw(spec["sources"])
            and re.fullmatch(r"sha256:[0-9a-f]{64}", item["draft"]),
            f"wrong declaration or freeze {key}",
        )
        cases = decode(read(folder, "cases.json", item["case_source"]))
        require(isinstance(cases, list) and cases, f"missing cases {key}")
        inputs = unique((p["name"], p["concept"]) for p in spec["inputs"])
        require("request" in inputs, f"missing request port {key}")
        expected = []
        for case in cases:
            name = case["id"]
            require(
                name and Path(name).name == name and case["basis"].strip() and case["expected"],
                f"missing independent reference {key}/{name}",
            )
            request = {**case["request"], **case.get("parameters", {})}
            extras = case.get("inputs", {})
            require(extras.keys() == inputs.keys() - {"request"}, f"wrong inputs {key}/{name}")
            for field, path in spec["qualification"].get("blobs", {}).items():
                checksum = request[field]
                read(folder, path, checksum)
                request[field] = {"@id": "urn:noema:blob:" + checksum}
            expected.append(
                {k: case[k] for k in ("id", "basis", "atol", "rtol") if k in case}
                | {"input": digest(raw(request)), "reference": digest(raw(case["expected"]))}
            )
            if extras:
                expected[-1]["inputs"] = {port: digest(raw(v)) for port, v in extras.items()}
        unique((c["id"], c) for c in expected)
        require(raw(expected) == raw(item["cases"]), f"wrong frozen cases {key}")
        specs[key] = spec
    unique((s["component"], key) for key, s in specs.items())
    return specs, folders


def scopes(specs, frozen):
    """Include material-only pins even though they do not add a workflow step."""
    result = {}

    def visit(key, stack):
        require(key not in stack, f"dependency cycle at {key}")
        if key not in result:
            spec = specs[key]
            pins = {frozen[key]["revision"]}
            for dep, revision in spec["dependencies"].items():
                require(
                    dep in frozen and revision == frozen[dep]["revision"],
                    f"unresolved dependency {key} -> {dep}",
                )
                pins.update(visit(dep, stack | {key}))
            result[key] = pins
        return result[key]

    for key in specs:
        visit(key, set())
    return result


def check_declaration(graph, folders, specs, key, item):
    folder, spec = folders[key], specs[key]
    component = spec["component"]
    version = spec["version"]
    pins = set(spec["dependencies"].values())
    require(graph.typed("Component") == {component}, f"wrong component {graph.name}")
    graph.expect(
        component,
        version=version,
        authorDecision=set(),
        description=spec["scope"],
        usesGraph=pins,
        **{DCT + "source": {"urn:noema:blob:" + digest(read(folder, "spec.json"))}},
    )
    require(not graph.typed("AuthorDecision"), f"decision in component graph {key}")
    claim = graph.one(component, "claim")
    graph.expect(
        claim,
        statement=spec["promise"],
        verificationMethod=spec["verification"],
        evidenceKind="test",
        minGrade=2,
    )
    graph.expect(graph.one(component, "requiresCheck"), type={N + "Check"}, claim={claim})
    if pins or graph.name in graph.nodes:
        graph.expect(graph.name, usesGraph=pins)
    check_ports(graph, spec)
    check_dependencies(graph, folders, specs, key)
    check_cases(graph, folder, spec, item)


def check_ports(graph, spec):
    component = spec["component"]
    graph.inputs = check_interface(graph, component, "in", "inputPort", "requires", spec["inputs"])
    graph.outputs = check_interface(
        graph, component, "out", "outputPort", "provides", spec["outputs"]
    )
    (graph.primary,) = (p["name"] for p in spec["outputs"] if "projectFrom" not in p)
    graph.projections = {p["name"]: p["pointer"] for p in spec["outputs"] if "projectFrom" in p}
    graph.spec = spec


def check_interface(graph, owner, direction, relation, concepts, ports):
    prefix = f"{graph.name}/{direction}/"
    nodes = unique((p["name"], prefix + quote(p["name"], safe="")) for p in ports)
    interface = {p["name"]: p["concept"] for p in ports}
    graph.expect(owner, **{relation: set(nodes.values()), concepts: set(interface.values())})
    for port in ports:
        name = port["name"]
        node = nodes[name]
        require(urlsplit(port["concept"]).scheme and name, f"bad port {node}")
        properties = {"resource": "information", "valueType": "object", "encoding": "json"}
        for key, value in port.items():
            if key in {"name", "concept", "fields"}:
                continue
            if key in {
                "hasUnit",
                "quantityKind",
                "subjectType",
                "subjectInstance",
                "subjectVariable",
                "subjectResource",
                "frame",
                "resourceState",
                "requiredComponent",
                "requiredGraph",
            }:
                value = {value}
            properties[key] = value
        for key in ("projectFrom", "differentFromPort", "sameSourceAs"):
            properties[key] = {nodes[port[key]]} if key in port else set()
        if "projectFrom" in port:
            require(
                direction == "out"
                and any(p["name"] == port["projectFrom"] and "projectFrom" not in p for p in ports)
                and port["pointer"].startswith("/"),
                f"invalid projection {node}",
            )
        else:
            require(N + "pointer" not in graph.nodes[node], f"unexpected pointer {node}")
        graph.expect(
            node, type={N + "Port"}, portName=name, concept={port["concept"]}, **properties
        )
        fields = port.get("fields", [])
        graph.expect(node, field={f"{node}/field/{i}" for i in range(len(fields))})
        for i, field in enumerate(fields):
            graph.expect(f"{node}/field/{i}", **field)
    return interface


def check_deliveries(graph, folder, specs, key):
    spec = specs[key]
    groups = spec.get("delivery", {})
    roots = {name: graph.name + "/delivery/" + name for name in groups}
    graph.expect(spec["component"], delivery=set(roots.values()))
    require(graph.typed("ImplementationMaterial") == set(roots.values()), f"delivery groups {key}")
    dependencies = set()
    for name, item in groups.items():
        root = roots[name]
        graph.expect(
            root,
            entryFile=key + "/" + item["entry"],
            function=item["function"],
            licenseFile=key + "/" + item["license"],
            dependency={root + "/dependency/" + dep for dep in item["dependencies"]},
        )
        require(
            raw(item["environment"]) == graph.one(root, "environment", RDF + "JSON").encode(),
            f"delivery environment {root}",
        )
        files = unique(
            (graph.literal(node, "name"), graph.one(node, "source"))
            for node in graph.values(root, "resource")
        )
        require(
            {item["entry"], item["license"]} <= set(item["files"])
            and files
            == unique(
                (key + "/" + path, "urn:noema:blob:" + digest(read(folder, path)))
                for path in item["files"]
            ),
            f"delivery files {root}",
        )
        for dep, group in item["dependencies"].items():
            revision = spec["dependencies"][dep]
            require(group in specs[dep]["delivery"], f"missing delivery {dep}/{group}")
            graph.expect(
                root + "/dependency/" + dep,
                usesGraph={revision},
                delivery={revision + "/delivery/" + group},
            )
            dependencies.add(dep)
    return dependencies


def check_dependencies(graph, folders, specs, key):
    folder, spec = folders[key], specs[key]
    calls = [call["component"] for call in spec.get("calls", [])]
    if spec["execution"]["mode"] == "process":
        calls.append(spec["execution"]["runner"])
    imports = spec.get("imports", {})
    used = set(calls) | imports.keys() | check_deliveries(graph, folder, specs, key)
    require(used == spec["dependencies"].keys(), f"wrong dependencies {key}")
    invoked = Counter(
        (graph.one(node, "invokes"), graph.one(node, "usesGraph")) for node in graph.typed("Invoke")
    )
    require(
        invoked == Counter((specs[dep]["component"], spec["dependencies"][dep]) for dep in calls),
        f"wrong Invoke targets {key}",
    )
    files = [(folder, name) for name in ["run.py", *spec["resources"]]]
    for paths in spec.get("exports", {}).values():
        files.extend((folder, path) for path in paths)
    for dep, groups in imports.items():
        require(groups, f"missing import groups {key} -> {dep}")
        for group in groups:
            files.extend((folders[dep], path) for path in specs[dep]["exports"][group])
    for directory, path in files:
        require(
            digest(read(directory, path)) in graph.materials, f"unpinned {key}: {directory / path}"
        )


def input_pins(case):
    return {"request": case["input"], **case.get("inputs", {})}


def input_path(port):
    return "input" if port == "request" else "input/" + quote(port, safe="")


def check_cases(graph, folder, spec, item):
    component, version = spec["component"], spec["version"]
    qualification = spec["qualification"]
    ids = set()
    for case in item["cases"]:
        cid = graph.name + "/case/" + quote(case["id"], safe="")
        ids.add(cid)
        graph.expect(
            cid,
            component={component},
            componentGraph={graph.name},
            version=version,
            axis=qualification["axis"],
            scope={cid + "/scope"},
            goal={cid + "/goal"},
            checker={cid + "/oracle"},
            oracle={cid + "/reference"},
            expectedOutcome="pass",
        )
        graph.expect(
            cid + "/goal",
            scope={cid + "/scope"},
            acceptance=graph.values(component, "claim"),
            outputPort=graph.values(component, "outputPort"),
        )
        pins = input_pins(case)
        require(pins.keys() == graph.inputs.keys(), f"case inputs {cid}")
        graph.expect(
            cid + "/scope",
            version=version,
            material={cid + "/" + input_path(port) for port in pins},
        )
        for port, checksum in pins.items():
            graph.expect(
                cid + "/" + input_path(port),
                port={graph.name + "/in/" + quote(port, safe="")},
                source={"urn:noema:blob:" + checksum},
                mediaType="application/json",
            )
        graph.expect(cid + "/reference", **{DCT + "description": case["basis"]})
        oracle = cid + "/oracle"
        graph.expect(oracle, evidenceKind="test")
        if "checker" in qualification:
            checker = qualification["checker"]
            graph.expect(
                oracle,
                source={"urn:noema:blob:" + digest(read(folder, checker["source"]))},
                function=checker["function"],
            )
        else:
            graph.expect(
                graph.one(oracle, "module"),
                name="comparator",
                source={"urn:noema:blob:" + digest(read(folder, "oracle.py"))},
            )
            params = decode(graph.one(oracle, "parameters", RDF + "JSON"))
            expected = {k: case[k] for k in ("atol", "rtol") if k in case}
            expected.update(
                {k: qualification[k] for k in ("comparison", "acquisition") if k in qualification}
            )
            require(
                raw(params) == raw({**expected, "case_scope": cid + "/scope"}),
                f"oracle parameters {cid}",
            )
        graph.expect(
            cid + "/reference",
            source={"urn:noema:blob:" + case["reference"]},
            mediaType="application/json",
        )
    require(ids == graph.typed("QualificationCase"), f"case revisions {graph.name}")


def library(root, *, check_graphs=False):
    index_bytes = read(root, "library.json")
    index = decode(index_bytes)
    require(type(index["format"]) is int and index["format"] == 2, "unexpected library index")
    rows = unique((row["graph"], row) for row in index["revisions"])
    lock_bytes = read(root, FREEZE)
    kit = root.parent
    if (kit / "inventory.json").exists():
        pins = decode(read(kit, "inventory.json"))
        require(
            sha256(index_bytes).hexdigest() == pins["library/library.json"]
            and read(kit, "freeze.json") == lock_bytes
            and sha256(lock_bytes).hexdigest() == pins["freeze.json"] == pins["library/" + FREEZE],
            "index or freeze differs from inventory",
        )
    frozen = decode(lock_bytes)
    specs, folders = declarations(root, frozen)
    scope = scopes(specs, frozen)
    revisions = unique((item["revision"], key) for key, item in frozen.items())
    require(rows.keys() == revisions.keys(), "index differs from freeze")
    files = set()
    releases = {}
    for name, key in revisions.items():
        row = rows[name]
        require(
            row["kind"] == "knowledge" and re.fullmatch(r"sha256:[0-9a-f]{64}", row["digest"]), name
        )
        admission(row, specs[key])
        data = read(root, row["path"], row["file_digest"])
        graph = Graph(data, row)
        if check_graphs:
            require(rdf_digest(data) == graph.digest, f"wrong graph digest {name}")
        graph.admission = row["admission"]
        files.add(row["path"])
        materials = unique((item["digest"], item["path"]) for item in row["materials"])
        require(set(materials) == set(blob_refs(graph.nodes)), f"material inventory {graph.name}")
        graph.materials = materials
        for checksum, path in materials.items():
            read(root, path, checksum)
            files.add(path)
        check_declaration(graph, folders, specs, key, frozen[key])
        graph.scope = scope[key]
        graph.group = specs[key]["group"]
        releases[graph.name] = graph
    inventory(root / "components", {Path(p).relative_to("components").as_posix() for p in files})
    return releases, frozen


def schedule(releases, frozen):
    keys = {item["revision"]: key for key, item in frozen.items()}
    groups = {}
    for release in releases.values():
        batch = groups.setdefault(release.group, {})
        for name in sorted(release.scope):
            key = keys[name]
            batch[key] = [case["id"] for case in frozen[key]["cases"]]
    return groups


def core_pins(core):
    # Read the pinned adapter literal, never the copy supplied by the execution.
    tree = ast.parse(read(core, "src/noema/assessment.py"))
    (adapter,) = (
        ast.literal_eval(node.value)
        for node in tree.body
        if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "_ORACLE" for t in node.targets)
    )
    lock = decode(read(core, "src/noema/datasets/ontology/lock.json"))
    modules = unique((m["graph"], m["sha256"]) for m in lock["modules"] + lock["noema_modules"])
    rules = (
        "assessment.py",
        "claim_proofs.py",
        "mappings.py",
        "material_values.py",
        "knowledge.py",
        "selected_call.py",
        "verifiers/__init__.py",
        "workflow.py",
        "scope_evidence.py",
    )
    rules_digest = digest(b"".join(read(core, "src/noema/" + name) for name in rules))
    return "urn:noema:blob:" + digest(adapter), modules, rules_digest


def rdf_digest(data):
    # Sealing and evidence audits use the locked RDF parser. Scheduling uses stdlib.
    from pyoxigraph import (
        CanonicalizationAlgorithm,
        Dataset,
        RdfFormat,
        parse,
        serialize,
    )

    dataset = Dataset(parse(data, format=RdfFormat.JSON_LD))
    dataset.canonicalize(CanonicalizationAlgorithm.RDFC_1_0)
    lines = serialize(dataset, format=RdfFormat.N_QUADS).splitlines(keepends=True)
    return digest(b"".join(sorted(lines)))


class Bundle:
    def __init__(self, project, pins):
        self.root = project / "evidence"
        manifest = decode(read(self.root, "manifest.json"))
        claimed = manifest.pop("digest")
        require(
            digest(json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()) == claimed,
            "manifest digest mismatch",
        )
        self.oracle, modules, self.rules = pins
        self.modules = manifest["modules"]
        require(
            self.modules and all(modules[k] == v for k, v in self.modules.items()),
            "missing or incorrect ontology pins",
        )
        self.rows = unique((row["graph"], row) for row in manifest["graphs"])
        self.roots = manifest["roots"]
        self.objects = unique((item["digest"], item["path"]) for item in manifest["blobs"])
        files = {"manifest.json"}
        for checksum, path in self.objects.items():
            require(path == "objects/" + checksum[7:], path)
            read(self.root, path, checksum)
            files.add(path)
        for name, row in self.rows.items():
            path = "graphs/" + sha256(name.encode()).hexdigest() + ".jsonld"
            require(row["path"] == path, path)
            files.add(path)
        inventory(self.root, files)
        require(
            decode(read(project, "export.json"))
            == {"roots": self.roots, "graphs": len(self.rows), "blobs": len(self.objects)},
            "export totals mismatch",
        )
        self.seen = set()
        self.linked = set()

    def graph(self, name, purpose=None):
        row = self.rows[name]
        if purpose:
            require([name, N + "graphPurpose", purpose] in row["registry"], f"wrong purpose {name}")
        data = read(self.root, row["path"])
        graph = Graph(data, row)
        require(rdf_digest(data) == graph.digest, f"graph digest mismatch {name}")
        if purpose == "knowledge":
            require(
                sorted(row["registry"])
                == sorted(
                    [[name, N + "graphPurpose", purpose], [name, N + "graphDigest", graph.digest]]
                ),
                f"wrong knowledge registry {name}",
            )
        self.seen.add(name)
        self.linked.update(blob_refs(graph.nodes))
        return graph

    def material(self, checksum):
        return read(self.root, self.objects[checksum], checksum)


def workflow_id(*parts):
    return "urn:noema:workflow:" + sha256(raw(parts)).hexdigest()


def expand(graph, owner, releases, stack=()):
    """Follow the fixed-case branch, expanding each call at its actual position."""
    require(graph.name not in stack, f"recursive Invoke {owner}")
    state = graph.one(owner, "entry")
    visited = set()
    while True:
        require(state not in visited, f"cycle {state}")
        visited.add(state)
        kind = graph.one(state, RDF + "type").removeprefix(N)
        require(
            kind in {"Check", "Data", "Final", "Bound", "Guard", "Invoke"},
            f"unexpected step {state}",
        )
        yield graph, state, kind
        if kind == "Final":
            return
        if kind == "Invoke":
            child = releases[graph.one(state, "usesGraph")]
            (component,) = child.typed("Component")
            graph.expect(state, invokes={component})
            yield from expand(child, component, releases, (*stack, graph.name))
        state = graph.one(state, "else" if kind == "Guard" else "next")


def bindings(run, token):
    return unique(
        (run.literal(b, "dataKey"), run.one(b, "value", RDF + "JSON").encode())
        for b in run.values(token, "binding")
    )


def port_map(plan, state, direction):
    return unique(
        (plan.literal(p, "portName"), plan.literal(p, "dataKey"))
        for p in plan.values(state, direction)
    )


def check_invocation(plan, state, release, inputs, outputs, *, qualification=False):
    plan.expect(
        state, type={N + "Invoke"}, invokes={release.spec["component"]}, usesGraph={release.name}
    )
    require(
        port_map(plan, state, "input") == inputs
        and port_map(plan, state, "output") == {release.primary: outputs[release.primary]},
        f"invocation bindings {state}",
    )
    # Only the primary output comes from Invoke. Its projections are local Bound steps.
    remaining = {outputs[name]: name for name in release.projections}
    while remaining:
        state = plan.one(state, "next")
        plan.expect(state, type={N + "Bound"}, source=set())
        target = plan.one(state, "output")
        key = plan.literal(target, "dataKey")
        require(
            port_map(plan, state, "input") == {"input": outputs[release.primary]}
            and port_map(plan, state, "output") == {"output": key}
            and key in remaining
            and decode(plan.one(state, "connection", RDF + "JSON"))
            == {"pointer": release.projections[remaining[key]]},
            f"projection mismatch {state}",
        )
        name = remaining.pop(key)
        if qualification:
            plan.expect(
                state,
                portGraph={release.name},
                concept={release.outputs[name]},
                sourcePort={release.name + "/out/" + quote(name, safe="")},
            )
    return plan.one(state, "next")


def projected(data, pointer):
    require(
        pointer.startswith("/") and not re.search(r"~(?![01])", pointer), f"bad pointer {pointer}"
    )
    value = decode(data)
    for token in pointer[1:].split("/"):
        key = token.replace("~1", "/").replace("~0", "~")
        if (
            isinstance(value, list)
            and re.fullmatch(r"0|[1-9][0-9]*", key)
            and int(key) < len(value)
        ):
            value = value[int(key)]
        elif isinstance(value, dict) and key in value:
            value = value[key]
        else:
            raise ValueError(f"missing projected field {pointer}")
    return raw(value)


def check_claim(run, definition, state, token, event, invocation):
    """Reconstruct the concrete subject from the pre-check checkpoint, not the receipt."""
    call, component, revision = invocation
    claim = definition.one(state, "claim")
    scope = (
        definition.one(state, "scope")
        if definition.values(state, "scope")
        else definition.one(claim, "scope")
    )
    values = unique((run.literal(b, "dataKey"), b) for b in run.values(token, "binding"))
    inputs = []
    for key in sorted(set(port_map(definition, state, "input").values())):
        binding = values[key]
        artifact = "urn:noema:blob:" + digest(run.one(binding, "value", RDF + "JSON").encode())
        inputs.append((key, artifact, sorted(run.values(binding, "origin"))))
    identity = {
        "claim": claim,
        "invocation": call,
        "component": component,
        "component_graph": revision,
        "implementation": component,
        "implementation_graph": revision,
    }
    subject = {**identity, "coverage": "", "bindings": inputs, "scope": scope}
    instance = (
        "urn:noema:claim-instance:"
        + sha256(json.dumps(subject, sort_keys=True).encode()).hexdigest()
    )
    proof = instance + "/proof/" + event.rsplit(":", 1)[-1]
    item = instance + "/judgment"
    run.expect(
        instance,
        claim={claim},
        invocation={call},
        component={component},
        componentGraph={revision},
        implementation={component},
        implementationGraph={revision},
        scope={scope},
        artifactBinding={f"{instance}/binding/{i}" for i in range(len(inputs))},
    )
    for i, (key, artifact, origins) in enumerate(inputs):
        run.expect(f"{instance}/binding/{i}", dataKey=key, artifact={artifact}, origin=set(origins))
    run.expect(
        proof,
        type={N + "ClaimProof"},
        claimInstance={instance},
        evidence={event},
        outcome="pass",
        independent=False,
        condition=set(),
        premise=set(),
    )
    run.expect(
        item,
        type={N + "Judgment"},
        claimInstance={instance},
        claim={claim},
        verdict="pass",
        condition=set(),
        evidence={event},
        proof={proof},
    )
    return {
        **identity,
        "execution_judgment": item,
        "verdict": "pass",
        "conditions": [],
        "evidence": [event],
        "proofs": [proof],
        "bindings": [{"data_key": k, "artifact": a, "origins": o} for k, a, o in inputs],
    }


def verify_run(bundle, plan, execution, path, initial, expected):
    run = bundle.graph(execution)
    judgment = workflow_id(execution, "judgment")
    run.expect(
        execution,
        type={N + "WorkflowRun"},
        status="completed",
        executesPlan={plan.name},
        usesGraph=plan.values(plan.name, "usesGraph") | {plan.name},
        judgment={judgment},
        checkpoint={workflow_id(execution, "checkpoint", len(path))},
    )
    require(
        run.one(execution, "initialData", RDF + "JSON").encode() == raw(initial),
        f"initial data {execution}",
    )
    events, evidence, passed = set(), set(), set()
    stack, claims = [], []
    root_call = None
    previous = workflow_id(execution, "checkpoint", 0)
    run.expect(previous, steps=0, sequence=0, status="running", event=set())
    token = run.one(previous, "token")
    for i, (definition, state, kind) in enumerate(path, 1):
        run.expect(token, state={state}, tokenId="root")
        event = workflow_id(execution, "action", i - 1, "root", state)
        events.add(event)
        checkpoint = workflow_id(execution, "checkpoint", i)
        run.expect(
            checkpoint,
            type={N + "Checkpoint"},
            steps=i,
            sequence=i,
            previous={previous},
            status="completed" if i == len(path) else "running",
            event={event},
        )
        types = {N + "WorkflowEvent"}
        if kind == "Guard":
            require(
                bindings(run, token)[definition.literal(state, "guardKey")] == b"false",
                f"guard {state}",
            )
        if kind == "Check":
            types.add(N + "CheckEvidence")
            evidence.add(event)
            passed.add(state)
            run.expect(
                event,
                passed=True,
                grade=2,
                outcome="pass",
                evidenceKind="test",
                claim=definition.values(state, "claim"),
            )
            if definition.values(state, "claim"):
                invocation = stack[-1][0] if stack else root_call
                claims.append(check_claim(run, definition, state, token, event, invocation))
        run.expect(event, type=types, sequence=i, state={state}, actionKey=event)
        used = run.values(event, PROV + "used")
        generated = run.values(event, PROV + "generated")
        require(definition.values(state, "source") <= used, f"missing source {state}")
        before = bindings(run, token)
        after = bindings(run, run.one(checkpoint, "token"))
        if kind == "Bound" and N + "connection" in definition.nodes[state]:
            pointer = decode(definition.one(state, "connection", RDF + "JSON"))["pointer"]
            source = port_map(definition, state, "input")["input"]
            target = port_map(definition, state, "output")["output"]
            require(
                after[target] == projected(before[source], pointer), f"wrong projection {state}"
            )
        for direction, relation, values in [
            ("input", "used", before),
            ("output", "generated", after),
        ]:
            if kind not in {"Bound", "Check"}:
                continue
            for mapping in definition.values(state, direction):
                key = definition.literal(mapping, "dataKey")
                port = definition.literal(mapping, "portName") if direction == "input" else key
                link = workflow_id(event, PROV + relation, port)
                require(
                    link in run.values(event, "artifactBinding"), f"missing port {state} {port}"
                )
                blob = "urn:noema:blob:" + digest(values[key])
                run.expect(link, portName=port, artifact={blob})
                require(
                    blob in run.values(event, PROV + relation), f"wrong artifact {state} {port}"
                )
        if kind == "Invoke":
            invocation = (
                event,
                definition.one(state, "invokes"),
                definition.one(state, "usesGraph"),
            )
            stack.append((invocation, port_map(definition, state, "output")))
            if definition is plan:
                root_call = invocation
            for mapping in definition.values(state, "input"):
                key = definition.literal(mapping, "dataKey")
                port = definition.literal(mapping, "portName")
                require(after[port] == before[key], f"wrong Invoke input {state}")
        if kind == "Final" and stack:
            _, outputs = stack.pop()
            for port, key in outputs.items():
                require(after[key] == before[port], f"wrong Invoke output {state}")
        for blob in used | generated:
            if blob.startswith(BLOB):
                require(blob[len("urn:noema:blob:") :] in bundle.objects, f"missing {blob}")
        for link in run.values(event, "artifactBinding"):
            blob = run.one(link, "artifact")
            require(blob in used | generated, f"unlinked artifact {link}")
            require(
                run.one(blob, "value", RDF + "JSON").encode()
                == bundle.material(blob[len("urn:noema:blob:") :]),
                f"artifact bytes {blob}",
            )
        previous, token = checkpoint, run.one(checkpoint, "token")
    proofs = {p for c in claims for p in c["proofs"]}
    run.expect(execution, event=events, proof=proofs)
    require(run.typed("ClaimProof") == proofs, f"unexpected proofs {execution}")
    require(
        run.typed("WorkflowEvent") == events and run.typed("CheckEvidence") == evidence, execution
    )
    run.expect(
        judgment,
        type={N + "Judgment"},
        accepted=True,
        evidence=evidence,
        missingCheck=set(),
        claimJudgment={c["execution_judgment"] for c in claims},
        condition=set(),
        unverified=set(),
    )
    run.expect(token, passedCheck=passed, frame=set(), state={path[-1][1]})
    require(plan.values(plan.name, "requiresCheck") <= passed, f"missing checks {execution}")
    actual = bindings(run, token)
    require(actual.keys() == expected.keys(), f"output keys {execution}")
    for key, value in actual.items():
        require(value == bundle.material(digest(value)), f"output object {key}")
        if expected[key] is not None:
            require(expected[key] == value, f"checkpoint mismatch {execution} {key}")
    return evidence, [c for c in claims if c["invocation"] == root_call[0]]


def checked_plan(bundle, receipt, release, scope):
    component = receipt["component"]
    goal = bundle.graph(receipt["goal"], "goal")
    proposal = bundle.graph(receipt["proposal"], "proposal")
    plan = bundle.graph(receipt["plan"], "plan")
    target = release.outputs[release.primary]
    owner = goal.name + "/goal"
    goal.expect(owner, type={N + "Goal"})
    check_interface(goal, owner, "in", "availablePort", "available", release.spec["inputs"])
    check_interface(
        goal,
        owner,
        "out",
        "requiredPort",
        "requires",
        [p for p in release.spec["outputs"] if p["name"] == release.primary],
    )
    selected = plan.one(plan.name, "selected")
    basis = plan.one(plan.name, "semanticBasis")
    for graph, kind, status in [(proposal, "Proposal", "proposed"), (plan, "Plan", "ready")]:
        graph.expect(
            graph.name,
            type={N + kind},
            status={N + status},
            goalGraph={goal.name},
            goal={goal.name + "/goal"},
            semanticBasis={basis},
            candidate={selected},
            maxCalls=1,
        )
        graph.expect(selected, usesComponent={component}, usesGraph={release.name})
    reasoning = bundle.graph(basis)
    reasoning.expect(
        basis,
        reasoningStatus={N + "consistent"},
        usesGraph=scope | {goal.name} | set(bundle.modules),
    )
    for key in ("reasoningGraph", "evidenceGraph"):
        bundle.graph(reasoning.one(basis, key))
    plan.expect(
        plan.name,
        usesGraph=scope | {goal.name},
        entry={plan.name + "/step/0"},
        requiresCheck=release.values(component, "requiresCheck"),
    )
    final = check_invocation(plan, plan.name + "/step/0", release, release.inputs, release.outputs)
    plan.expect(final, type={N + "Final"}, next=set())
    plan.expect(
        plan.one(plan.name, "resultBinding"),
        concept={target},
        dataKey={target},
        sourcePort={release.name + "/out/" + quote(release.primary, safe="")},
        portGraph={release.name},
    )
    return plan


def assess(bundle, releases, release, case, frozen, scope, requests, reference):
    result = case["assessment"]
    graph = bundle.graph(result["assessment_graph"], "assessment")
    root = graph.name
    base = root.split("/result/")[0]
    execution = base + "/execution"
    judgment = root + "/judgment"
    cid = case["case"]
    (component,) = release.typed("Component")
    version = release.literal(component, "version")
    axis = release.literal(cid, "axis")
    expected = {
        "assessment_graph": root,
        "axis": axis,
        "certificate": None,
        "claim_judgments": [judgment],
        "code": "pass",
        "component_graph": release.name,
        "evidence_kind": ["test"],
        "execution": execution,
        "grade": 2,
        "implementation": component,
        "implementation_graph": release.name,
        "implementation_version": version,
        "judgment": judgment,
        "limits": [],
        "positive": True,
        "scope": cid + "/scope",
        "scope_version": version,
        "stage": "oracle",
        "status": "passed",
        "verdict": "pass",
    }
    pins = scope | set(bundle.modules)
    graph.expect(
        root,
        status="passed",
        execution={execution},
        rulesDigest=bundle.rules,
        executionDigest=bundle.rows[execution]["digest"],
        caseJudgment={judgment},
        claimJudgment={judgment},
        usesGraph=pins,
        judgment={judgment},
    )
    for name in scope:
        graph.expect(name, graphDigest=releases[name].digest)
    plan = bundle.graph(base + "/plan")
    plan.expect(
        plan.name,
        entry={base + "/input/0"},
        usesGraph=pins,
        requiresCheck=release.values(component, "requiresCheck")
        | {base + "/claim/0", base + "/oracle"},
    )
    inputs = {name: "input/" + name for name in requests}
    outputs = {name: "output/" + name for name in release.outputs}
    invoke = base + "/invoke"
    for i, name in enumerate(sorted(requests)):
        plan.expect(
            f"{base}/input/{i}",
            type={N + "Data"},
            next={f"{base}/input/{i + 1}" if i + 1 < len(inputs) else invoke},
            source={"urn:noema:blob:" + digest(requests[name])},
            mediaType="application/json",
            resultKey=inputs[name],
        )
    check = check_invocation(plan, invoke, release, inputs, outputs, qualification=True)
    claim = release.one(component, "claim")
    plan.expect(plan.name, acceptance={claim})
    require(
        check == base + "/claim/0" and port_map(plan, check, "input") == outputs,
        f"wrong claim inputs {cid}",
    )
    plan.expect(
        check,
        type={N + "Check"},
        claim={claim},
        assessesInvocation={invoke},
        scope={cid + "/scope"},
        next={base + "/reference"},
    )
    oracle = base + "/oracle"
    plan.expect(
        base + "/reference",
        type={N + "Data"},
        next={oracle},
        source={"urn:noema:blob:" + frozen["reference"]},
        mediaType="application/json",
        resultKey="reference",
    )
    plan.expect(base + "/final", type={N + "Final"}, next=set())
    plan.expect(
        oracle,
        type={N + "Check"},
        next={base + "/final"},
        source={bundle.oracle},
        function="check",
        evidence={cid + "/oracle", cid + "/reference"},
        module={base + "/oracle-module"} | release.values(cid + "/oracle", "module"),
    )
    plan.expect(
        base + "/oracle-module",
        name="case_oracle",
        source=release.values(cid + "/oracle", "source"),
    )
    defaults = release.values(cid + "/oracle", "parameters", RDF + "JSON")
    parameters = {
        "scope": cid + "/scope",
        "function": release.literal(cid + "/oracle", "function"),
        "defaults": decode(next(iter(defaults))) if defaults else {},
    }
    require(
        raw(decode(plan.one(oracle, "parameters", RDF + "JSON"))) == raw(parameters),
        f"oracle parameters {cid}",
    )
    expected_data = {inputs[k]: v for k, v in requests.items()}
    expected_data.update(dict.fromkeys(outputs.values()))
    expected_data["reference"] = reference
    require(
        port_map(plan, oracle, "input") == {k: k for k in expected_data},
        f"wrong oracle inputs {cid}",
    )
    path = list(expand(plan, plan.name, releases))
    evidence, claims = verify_run(bundle, plan, execution, path, {}, expected_data)
    require(len(claims) == 2 and all(c["claim"] == claim for c in claims), f"claim checks {cid}")
    expected["claim_results"] = [
        {**c, "judgment": judgment, "scope": cid + "/scope", "positive": True}
        for c in sorted(claims, key=lambda item: item["execution_judgment"])
    ]
    require(raw(result) == raw(expected), f"assessment receipt {cid}")
    graph.expect(
        judgment,
        case={cid},
        componentGraph={release.name},
        component={component},
        positive=True,
        axis=axis,
        scope={cid + "/scope"},
        checker={cid + "/oracle"},
        oracle={cid + "/reference"},
        claim={claim},
        executionJudgment={c["execution_judgment"] for c in claims},
        proof={p for c in claims for p in c["proofs"]},
        evidence=evidence,
        grade=2,
        stage="oracle",
        verdict="pass",
        code="pass",
    )


def project_audit(project, releases, frozen, counts, pins):
    local = decode(read(project, "freeze.json"))
    require(local and not (project / "errors").exists(), f"empty or failed project {project}")
    require(raw(local) == raw(frozen), f"incomplete or conflicting freeze {project}")
    inventory(project / "receipts", {key + ".json" for key in local})
    bundle = Bundle(project, pins)
    subset = unique((item["revision"], releases[item["revision"]]) for item in local.values())
    roots, artifacts, materials = set(), set(), set()
    project_id = None
    if (project / ".noema/project.json").exists():
        project_id = decode(read(project, ".noema/project.json"))["id"]
    for key, item in local.items():
        receipt = decode(read(project, "receipts/" + key + ".json"))
        release = subset[item["revision"]]
        (component,) = release.typed("Component")
        published = bundle.graph(release.name, "knowledge")
        require(
            published.digest == release.digest and published.declaration() == release.declaration(),
            f"wrong release {key}",
        )
        require(release.materials.keys() <= bundle.objects.keys(), f"incomplete materials {key}")
        require(
            receipt["component"] == component and receipt["graph"] == release.name,
            f"wrong receipt {key}",
        )
        if "publication" in receipt:
            entry = receipt["publication"]
            record = release.admission
            require(
                entry["graph"] == release.name
                and entry["digest"] == release.digest
                and entry["review"] == record["review"]
                and entry["admission_digest"] == record["digest"]
                and entry["compared"]
                == [{k: c[k] for k in ("component", "graph")} for c in record["reuse_candidates"]]
                and "library.json" in entry["files"],
                f"wrong admission receipt {key}",
            )
        project_id = project_id or receipt["goal"].split("/qualification/")[0]
        base = project_id + "/qualification/" + key + "/" + release.literal(component, "version")
        require(receipt["goal"] == base + "/goal", f"wrong project {key}")
        scope = release.scope
        require(scope <= subset.keys(), f"missing dependency for {key}")
        require(receipt["scope"] == sorted(scope), f"wrong scope {key}")
        plan = checked_plan(bundle, receipt, release, scope)
        path = list(expand(plan, plan.name, subset))
        roots.update([receipt["goal"], receipt["proposal"], plan.name])
        cases = unique((c["id"], c) for c in receipt["cases"])
        require(sorted(cases) == sorted(c["id"] for c in item["cases"]), f"case inventory {key}")
        for fixture in item["cases"]:
            name = fixture["id"]
            case = cases[name]
            suffix = quote(name, safe="")
            cid = release.name + "/case/" + suffix
            execution = base + "/run/" + suffix
            artifact = key + "/" + name + ".json"
            require(
                case["case"] == cid
                and case["execution"] == execution
                and case["artifact"] == "artifacts/" + artifact
                and case["judgment"] == workflow_id(execution, "judgment")
                and case["steps"] == len(path)
                and case["request_sha256"] == fixture["input"]
                and ("inputs_sha256" in case) == ("inputs" in fixture)
                and case.get("inputs_sha256") == fixture.get("inputs"),
                f"case receipt {cid}",
            )
            artifacts.add(artifact)
            answer = raw(decode(read(project, case["artifact"], case["artifact_sha256"])))
            pins_by_port = input_pins(fixture)
            fixed = {input_path(port): checksum for port, checksum in pins_by_port.items()}
            fixed["reference"] = fixture["reference"]
            for role, checksum in fixed.items():
                file = key + "/" + name + "-" + role + ".json"
                materials.add(file)
                read(project / "materials", file, checksum)
            requests = {port: bundle.material(value) for port, value in pins_by_port.items()}
            sources = {release.inputs[port]: value for port, value in requests.items()}
            outputs = {release.outputs[release.primary]: answer}
            for port, pointer in release.projections.items():
                outputs[release.outputs[port]] = projected(answer, pointer)
            if "inputs" in fixture:
                require(
                    raw(decode(answer)["inputs"])
                    == raw({port: decode(requests[port]) for port in fixture["inputs"]}),
                    f"report inputs {cid}",
                )
            reference = bundle.material(fixture["reference"])
            verify_run(
                bundle,
                plan,
                execution,
                path,
                {source: decode(value) for source, value in sources.items()},
                {**sources, **outputs},
            )
            assess(bundle, subset, release, case, fixture, scope, requests, reference)
            roots.update([execution, case["assessment"]["assessment_graph"]])
            counts.update(kind for _, _, kind in path)
            counts["cases"] += 1
            counts["projections"] += len(release.projections)
            counts["extra_inputs"] += len(fixture.get("inputs", {}))
            counts["claim_results"] += len(case["assessment"]["claim_results"])
    inventory(project / "artifacts", artifacts)
    inventory(project / "materials", materials)
    require(sorted(roots) == bundle.roots, f"wrong evidence roots {project}")
    require(bundle.seen == set(bundle.rows), f"unexpected graphs {set(bundle.rows) - bundle.seen}")
    require(bundle.linked == bundle.objects.keys(), f"wrong evidence materials {project}")
    counts["graphs"] += len(bundle.rows)
    counts["objects"] += len(bundle.objects)
    return project_id


def assignments(projects, releases, frozen):
    if len(projects) == 1:
        return {projects[0]: frozen}
    batches = schedule(releases, frozen)
    paths = unique((project.name, project) for project in projects)
    require(paths.keys() == batches.keys(), "missing or unexpected qualification groups")
    return {paths[group]: {key: frozen[key] for key in batch} for group, batch in batches.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path, metavar="LIBRARY")
    parser.add_argument("projects", nargs="*", type=Path, metavar="PROJECT")
    parser.add_argument("--core", type=Path, default=Path(__file__).resolve().parents[2] / "noema")
    parser.add_argument(
        "--schedule", action="store_true", help="print required groups and cases only"
    )
    args = parser.parse_args()
    if bool(args.projects) == args.schedule:
        parser.error("supply qualification projects or --schedule")
    releases, frozen = library(args.library.resolve(), check_graphs=not args.schedule)
    if args.schedule:
        print(json.dumps(schedule(releases, frozen)))
        return
    pins = core_pins(args.core.resolve())
    counts, projects = Counter(), set()
    for project, expected in assignments(args.projects, releases, frozen).items():
        project_id = project_audit(project, releases, expected, counts, pins)
        require(project_id not in projects, f"duplicate project {project}")
        projects.add(project_id)
    print(
        json.dumps(
            {
                "status": "passed",
                "projects": len(projects),
                "revisions": len(frozen),
                "unique_cases": sum(len(v["cases"]) for v in frozen.values()),
                "receipts": counts["cases"],
                "claim_results": counts["claim_results"],
                "extra_inputs": counts["extra_inputs"],
                "projections": counts["projections"],
                "invokes": counts["Invoke"],
                "guard_else": counts["Guard"],
                "graphs": counts["graphs"],
                "objects": counts["objects"],
            }
        )
    )


if __name__ == "__main__":
    try:
        main()
    except (
        OSError,
        ValueError,
        LookupError,
        TypeError,
        AttributeError,
        RecursionError,
        SyntaxError,
        ImportError,
    ) as exc:
        print(f"Publication audit failed: {exc}", file=sys.stderr)
        sys.exit(1)
