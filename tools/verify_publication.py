"""Offline audit of the frozen 51-revision, 103-case publication. No code is loaded from it."""

import argparse
import json
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path
from urllib.parse import quote


N = "https://w3id.org/noema/"
PROV = "http://www.w3.org/ns/prov#"
RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
XSD = "http://www.w3.org/2001/XMLSchema#"
BLOB = "urn:noema:blob:sha256:"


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


def read(root, name, expected=None):
    path = root / name
    require(
        path.resolve().is_relative_to(root.resolve()) and path.is_file(), f"invalid file {path}"
    )
    data = path.read_bytes()
    if expected is not None:
        require(digest(data) == expected, f"byte digest mismatch {path}")
    return data


def inventory(root, expected):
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


def library(root):
    index_bytes = read(root, "library.json")
    index = decode(index_bytes)
    require(index["format"] == 1 and len(index["revisions"]) == 51, "unexpected library index")
    kit = root.parent
    lock = kit / "freeze.json"
    if not lock.exists():
        lock = root / "docs/qualification/freeze.json"
    lock_bytes = lock.read_bytes()
    if (kit / "inventory.json").exists():
        pins = decode(read(kit, "inventory.json"))
        require(
            sha256(index_bytes).hexdigest() == pins["library/library.json"],
            "index differs from inventory",
        )
        if "freeze.json" in pins:
            require(
                sha256(lock_bytes).hexdigest() == pins["freeze.json"],
                "freeze differs from inventory",
            )
    frozen = decode(lock_bytes)
    require(
        len(frozen) == 51 and sum(len(s["cases"]) for s in frozen.values()) == 103,
        "invalid freeze totals",
    )
    files = set()
    releases = {}
    for row in index["revisions"]:
        require(row["kind"] == "knowledge", row["graph"])
        graph = Graph(read(root, row["path"], row["file_digest"]), row)
        files.add(row["path"])
        materials = unique((item["digest"], item["path"]) for item in row["materials"])
        require(set(materials) == set(blob_refs(graph.nodes)), f"material inventory {graph.name}")
        graph.materials = materials
        for item in row["materials"]:
            read(root, item["path"], item["digest"])
            files.add(item["path"])
        (component,) = graph.typed("Component")
        require(graph.name == component + ":" + graph.literal(component, "version"), graph.name)
        releases[graph.name] = graph
    inventory(root / "components", {p.removeprefix("components/") for p in files})
    require(
        len(releases) == 51
        and sum(len(g.typed("QualificationCase")) for g in releases.values()) == 103,
        "incomplete frozen library",
    )
    require(
        {item["revision"] for item in frozen.values()} == set(releases), "index differs from freeze"
    )
    return releases, frozen


class Bundle:
    def __init__(self, project):
        self.root = project / "evidence"
        manifest = decode(read(self.root, "manifest.json"))
        claimed = manifest.pop("digest")
        require(
            digest(json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()) == claimed,
            "manifest digest mismatch",
        )
        self.modules = manifest["modules"]
        require(self.modules, "missing ontology pins")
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
        if (project / "export.json").exists():
            require(
                decode(read(project, "export.json"))
                == dict(roots=self.roots, graphs=len(self.rows), blobs=len(self.objects)),
                "export totals mismatch",
            )
        self.seen = set()

    def graph(self, name, purpose=None):
        self.seen.add(name)
        row = self.rows[name]
        if purpose:
            require([name, N + "graphPurpose", purpose] in row["registry"], f"wrong purpose {name}")
        return Graph(read(self.root, row["path"]), row)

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
        run.expect(event, type=types, sequence=i, state={state}, actionKey=event)
        used = run.values(event, PROV + "used")
        generated = run.values(event, PROV + "generated")
        require(definition.values(state, "source") <= used, f"missing source {state}")
        before = bindings(run, token)
        after = bindings(run, run.one(checkpoint, "token"))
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
            for mapping in definition.values(state, "input"):
                key = definition.literal(mapping, "dataKey")
                port = definition.literal(mapping, "portName")
                require(after[port] == before[key], f"wrong Invoke input {state}")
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
    run.expect(execution, event=events)
    require(
        run.typed("WorkflowEvent") == events and run.typed("CheckEvidence") == evidence, execution
    )
    run.expect(
        judgment, type={N + "Judgment"}, accepted=True, evidence=evidence, missingCheck=set()
    )
    run.expect(token, passedCheck=passed, frame=set(), state={path[-1][1]})
    require(plan.values(plan.name, "requiresCheck") <= passed, f"missing checks {execution}")
    actual = bindings(run, token)
    require(actual.keys() == expected.keys(), f"output keys {execution}")
    for key, value in actual.items():
        require(value == bundle.material(digest(value)), f"output object {key}")
        if expected[key] is not None:
            require(expected[key] == value, f"checkpoint mismatch {execution} {key}")
    return evidence


def checked_plan(bundle, receipt, release, scope):
    component = receipt["component"]
    goal = bundle.graph(receipt["goal"], "goal")
    proposal = bundle.graph(receipt["proposal"], "proposal")
    plan = bundle.graph(receipt["plan"], "plan")
    source = release.one(component, "requires")
    target = release.one(component, "provides")
    goal.expect(goal.name + "/goal", type={N + "Goal"}, available={source}, requires={target})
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
        requiresCheck={release.name + "/workflow/verify"},
    )
    plan.expect(
        plan.name + "/step/0",
        type={N + "Invoke"},
        invokes={component},
        usesGraph={release.name},
        next={plan.name + "/step/1"},
    )
    plan.expect(plan.name + "/step/1", type={N + "Final"})
    plan.expect(
        plan.one(plan.name, "resultBinding"),
        concept={target},
        dataKey={target},
        sourcePort={release.name + "/out"},
        portGraph={release.name},
    )
    return plan, source, target


def assess(bundle, releases, release, case, frozen, scope, request, reference):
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
    expected = dict(
        assessment_graph=root,
        axis=axis,
        certificate=None,
        claim_judgments=[judgment],
        code="pass",
        component_graph=release.name,
        evidence_kind=["test"],
        execution=execution,
        grade=2,
        implementation=component,
        implementation_graph=release.name,
        implementation_version=version,
        judgment=judgment,
        limits=[],
        positive=True,
        scope=cid + "/scope",
        scope_version=version,
        stage="oracle",
        status="passed",
        verdict="pass",
    )
    require(raw(result) == raw(expected), f"assessment receipt {cid}")
    pins = scope | set(bundle.modules)
    graph.expect(
        root,
        status="passed",
        execution={execution},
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
        requiresCheck={release.name + "/workflow/verify", base + "/claim/0", base + "/oracle"},
    )
    steps = [
        ("input/0", "Data"),
        ("invoke", "Invoke"),
        ("claim/0", "Check"),
        ("reference", "Data"),
        ("oracle", "Check"),
        ("final", "Final"),
    ]
    for i, (name, kind) in enumerate(steps):
        following = {base + "/" + steps[i + 1][0]} if i + 1 < len(steps) else set()
        plan.expect(base + "/" + name, type={N + kind}, next=following)
    plan.expect(base + "/invoke", invokes={component}, usesGraph={release.name})
    plan.expect(base + "/claim/0", claim={release.name + "/claim"})
    for name, key in [("input/0", "input"), ("reference", "reference")]:
        plan.expect(
            base + "/" + name,
            source={"urn:noema:blob:" + frozen[key]},
            mediaType="application/json",
            resultKey="input/request" if key == "input" else key,
        )
    oracle = base + "/oracle"
    plan.expect(
        oracle,
        source={BLOB + "3dc16882f875235757a5c3d781c3ce948b134ce4198537c16459df59da4078ee"},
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
    parameters = dict(
        scope=cid + "/scope",
        function=release.literal(cid + "/oracle", "function"),
        defaults=decode(next(iter(defaults))) if defaults else {},
    )
    require(
        raw(decode(plan.one(oracle, "parameters", RDF + "JSON"))) == raw(parameters),
        f"oracle parameters {cid}",
    )
    output = "output/" + release.literal(release.name + "/out", "portName")
    path = list(expand(plan, plan.name, releases))
    evidence = verify_run(
        bundle,
        plan,
        execution,
        path,
        {},
        {"input/request": request, "reference": reference, output: None},
    )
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
        claim={release.name + "/claim"},
        evidence=evidence,
        grade=2,
        stage="oracle",
        verdict="pass",
        code="pass",
    )


def project_audit(project, releases, frozen, counts):
    local = decode(read(project, "freeze.json"))
    require(local and not (project / "errors").exists(), f"empty or failed project {project}")
    inventory(project / "receipts", {key + ".json" for key in local})
    bundle = Bundle(project)
    subset = unique((item["revision"], releases[item["revision"]]) for item in local.values())
    roots, artifacts, materials = set(), set(), set()
    project_id = None
    if (project / ".noema/project.json").exists():
        project_id = decode(read(project, ".noema/project.json"))["id"]
    for key, item in local.items():
        require(raw(frozen[key]) == raw(item), f"conflicting freeze {key}")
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
        project_id = project_id or receipt["goal"].split("/qualification/")[0]
        base = project_id + "/qualification/" + key + "/" + release.literal(component, "version")
        require(receipt["goal"] == base + "/goal", f"wrong project {key}")
        scope = {g.name for g, _, _ in expand(release, component, subset)}
        require(receipt["scope"] == sorted(scope), f"wrong scope {key}")
        plan, source, target = checked_plan(bundle, receipt, release, scope)
        path = list(expand(plan, plan.name, subset))
        roots.update([receipt["goal"], receipt["proposal"], plan.name])
        cases = unique((c["id"], c) for c in receipt["cases"])
        require(sorted(cases) == sorted(c["id"] for c in item["cases"]), f"case inventory {key}")
        require(
            {c["case"] for c in cases.values()} == release.typed("QualificationCase"),
            f"case revisions {key}",
        )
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
                and case["request_sha256"] == fixture["input"],
                f"case receipt {cid}",
            )
            artifacts.add(artifact)
            answer = raw(decode(read(project, case["artifact"], case["artifact_sha256"])))
            for role in ("input", "reference"):
                checksum = fixture[role]
                release.expect(cid + "/" + role, source={"urn:noema:blob:" + checksum})
                file = key + "/" + name + "-" + role + ".json"
                materials.add(file)
                if (project / "materials").exists():
                    read(project / "materials", file, checksum)
            request = bundle.material(fixture["input"])
            reference = bundle.material(fixture["reference"])
            verify_run(
                bundle,
                plan,
                execution,
                path,
                {source: decode(request)},
                {source: request, target: answer},
            )
            assess(bundle, subset, release, case, fixture, scope, request, reference)
            roots.update([execution, case["assessment"]["assessment_graph"]])
            counts.update(kind for _, _, kind in path)
            counts["cases"] += 1
    inventory(project / "artifacts", artifacts)
    if (project / "materials").exists():
        inventory(project / "materials", materials)
    require(sorted(roots) == bundle.roots, f"wrong evidence roots {project}")
    require(bundle.seen == set(bundle.rows), f"unexpected graphs {set(bundle.rows) - bundle.seen}")
    counts["graphs"] += len(bundle.rows)
    counts["objects"] += len(bundle.objects)
    return project_id, local.keys()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path, metavar="LIBRARY")
    parser.add_argument("projects", nargs="+", type=Path, metavar="PROJECT")
    args = parser.parse_args()
    releases, frozen = library(args.library.resolve())
    covered, counts, projects = set(), Counter(), set()
    for project in args.projects:
        project_id, keys = project_audit(project, releases, frozen, counts)
        covered.update(keys)
        require(project_id not in projects, f"duplicate project {project}")
        projects.add(project_id)
    require(covered == frozen.keys(), f"missing revisions {sorted(frozen.keys() - covered)}")
    sources = unique(
        (p.parent.name, p) for p in (args.library / "authoring").glob("*/*/cases.json")
    )
    for key, item in frozen.items():
        require(
            digest(sources[key].read_bytes()) == item["case_source"], f"case source changed {key}"
        )
    print(
        json.dumps(
            dict(
                status="passed",
                projects=len(projects),
                revisions=len(frozen),
                unique_cases=sum(len(v["cases"]) for v in frozen.values()),
                receipts=counts["cases"],
                invokes=counts["Invoke"],
                guard_else=counts["Guard"],
                graphs=counts["graphs"],
                objects=counts["objects"],
            )
        )
    )


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, LookupError, TypeError, AttributeError, RecursionError) as exc:
        print(f"Publication audit failed: {exc}", file=sys.stderr)
        sys.exit(1)
