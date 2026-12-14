"""Attach local process materials and fixed qualification cases to a native draft."""

from urllib.parse import quote

from catalog import BINDINGS, digest, local_file, raw
from noema import authoring
from noema.authoring import CONTEXT, literal, ports, ref

IAO = "http://purl.obolibrary.org/obo/IAO_0000030"


def objective(study, iri):
    primary = [p for p in study.spec["outputs"] if "projectFrom" not in p]
    goal = {
        "@id": iri + "/goal", "@type": "Goal", "title": study.spec["title"],
        "requires": ref(study.output), "available": [ref(c) for c in study.inputs.values()],
        "availablePort": ports(study.spec["inputs"], iri, "in"),
        "requiredPort": ports(primary, iri, "out"),
    }
    return {"@context": CONTEXT, "@id": iri, "@graph": [goal]}


class Revision:
    def __init__(self, study, catalog, folder):
        self.s = study
        self.catalog = catalog
        self.folder = folder
        self.files = {}
        self.pins = set(study.spec["dependencies"].values())
        self.claim = study.graph + "/claim"
        self.scope = study.component + "/scope"
        self.helper = BINDINGS / "prepare.py"

    def blob(self, path):
        checksum = digest(path.read_bytes())
        self.files[checksum] = path
        return ref("urn:noema:blob:" + checksum)

    def material(self, name, data):
        path = self.folder / (name + ".json")
        path.parent.mkdir(parents=True, exist_ok=True)
        content = raw(data)
        if path.exists():
            if path.read_bytes() != content:
                raise ValueError(f"Different material already at {path}")
        else:
            path.write_bytes(content)
        return {
            "@type": "Material",
            "mediaType": "application/json",
            "byteLength": path.stat().st_size,
            "source": self.blob(path),
        }

    def assets(self, root, paths):
        return [
            {"@id": root + "/asset/" + str(i), "name": name, "source": self.blob(path)}
            for i, (name, path) in enumerate(sorted(paths.items()))
        ]

    def delivery(self, group, item):
        s = self.s
        root = s.graph + "/delivery/" + group
        paths = {f"{s.key}/{name}": s.directory / name for name in item["files"]}
        result = {
            "@id": root, "@type": "ImplementationMaterial",
            "effect": s.effect,
            "entryFile": f"{s.key}/{item['entry']}", "function": item["function"],
            "licenseFile": f"{s.key}/{item['license']}",
            "environment": literal(item["environment"]), "resource": self.assets(root, paths),
        }
        for dep, name in sorted(item["dependencies"].items()):
            graph = s.spec["dependencies"][dep]
            result.setdefault("dependency", []).append({
                "@id": root + "/dependency/" + dep,
                "usesGraph": ref(graph), "delivery": ref(graph + "/delivery/" + name),
            })
        return result

    def binding(self, spec):
        name = spec["source"]
        if name.startswith("bindings/"):
            path = local_file(BINDINGS, name.removeprefix("bindings/"))
        else:
            path = local_file(self.s.directory, name)
        return authoring.binding({"effect": "pure", **spec, "source": self.blob(path)["@id"]})

    def invoke(self, name, key, request, target, *, entry=None):
        child = self.catalog[key]
        delegation = {} if entry is None else {"delegatedSource": entry}
        self.flow.step(
            name,
            "Invoke",
            {child.inp: request},
            {child.out: target},
            invokes=ref(child.component),
            usesGraph=ref(child.graph),
            effect=child.effect if entry is None else self.s.job_effect,
            **delegation,
        )

    def clarification(self, args, config):
        self.flow.step("clarity", "Bound", args, {"waiting": "waiting"}, **self.binding(config["when"]))
        gate = self.flow.step("gate", "Guard", guardKey="waiting", equals=True)
        answer = config["answer"]
        self.flow.step(
            "question",
            "External",
            args,
            effect="external",
            resultKey=answer["name"],
            answerPort=ports([answer], self.s.graph, "answer")[0],
            **{k: config[k] for k in ("question", "respondentRole", "acceptanceBasis", "onUnable")},
        )
        gate["then"] = gate.pop("next")
        self.flow.step(
            "clarify",
            "Bound",
            {**args, "answer": answer["name"]},
            args,
            **self.binding(config["apply"]),
        )
        return gate

    def dependencies(self, args):
        s = self.s
        for call in s.calls:
            alias = call["as"]
            self.flow.step(
                "prepare-" + alias,
                "Bound",
                args,
                {"request": alias + "-input"},
                **self.binding(call["prepare"]),
            )
            self.invoke("invoke-" + alias, call["component"], alias + "-input", alias + "-report")
            if call["receive"] == "output":
                args[alias] = alias + "-report"
            else:
                self.flow.step(
                    "receive-" + alias,
                    "Bound",
                    {"report": alias + "-report"},
                    {"value": alias},
                    source=self.blob(self.helper),
                    function="unwrap",
                    effect="pure",
                )
                args[alias] = alias
        if "transform" in s.spec:
            self.flow.step(
                "transform",
                "Bound",
                args,
                {s.inp: "transformed"},
                **self.binding(s.spec["transform"]),
            )
            return {s.inp: "transformed"}
        return args

    def process(self, document):
        s = self.s
        self.flow = authoring.Workflow(document)
        criterion = self.claim + "/criterion"
        args = {name: name for name in s.inputs}
        config = s.spec.get("clarification")
        if config:
            gate = self.clarification(args, config)
        start = len(self.flow.steps)
        args = self.dependencies(args)
        e = s.execution
        job = {k: e[k] for k in ("python", "python_version", "packages", "commands", "options")}
        job["path"] = s.key + "/run.py"
        job["entry"] = self.blob(s.directory / "run.py")
        job["resources"] = {
            name: self.blob(asset) for name, asset in s.process_files(self.catalog).items()
        }
        self.flow.step(
            "configure", "Bound", args, {"job": "job"},
            source=self.blob(self.helper), parameters=literal(job), effect="pure",
        )
        self.invoke("solve", e["runner"], "job", "receipt", entry=job["entry"])
        supplied = {name: args[name] for name in s.inputs}
        self.flow.step(
            "deliver", "Bound", {**supplied, "receipt": "receipt"}, {"report": "report"},
            source=self.blob(self.helper), function="deliver", effect="pure",
            parameters=literal({"scope": self.scope}),
        )
        check_files = s.resources("check")
        check_files["criterion.py"] = s.directory / "check.py"
        profile = e["python"].removeprefix("profile:") if e["python"].startswith("profile:") else None
        checker = {
            "effect": s.check_effect,
            "source": self.blob(BINDINGS / "check.py"),
            "function": "check",
            "parameters": literal({"scope": self.scope, "profile": profile}),
            "resource": self.assets(criterion, check_files),
        }
        if config:
            gate["else"] = ref(self.flow.steps[start]["@id"])
        self.flow.finish(checker, supplied, {s.out: s.out})

    def qualification(self, case, component):
        s = self.s
        root = s.case_id(case)
        scope = root + "/scope"
        oracle = root + "/oracle"
        q = s.qualification
        if "checker" in q:
            checker = self.binding(q["checker"])
        else:
            params = {k: case[k] for k in ("atol", "rtol") if k in case}
            params.update(case_scope=scope, comparison=q["comparison"])
            if "acquisition" in q:
                params["acquisition"] = q["acquisition"]
            checker = {
                "effect": s.oracle_effect,
                "source": self.blob(BINDINGS / "reference.py"),
                "function": "check",
                "parameters": literal(params),
                "module": {
                    "@id": oracle + "/module",
                    "name": "comparator",
                    "source": self.blob(s.directory / "oracle.py"),
                },
            }
            if resources := s.resources("oracle"):
                checker["resource"] = self.assets(oracle, resources)
        fixtures = []
        values = {s.inp: s.request(case), **case.get("inputs", {})}
        for port in component["inputPort"]:
            name = port["portName"]
            suffix = "" if name == s.inp else "/" + quote(name, safe="")
            fixture = self.material(case["id"] + "-input" + suffix, values[name])
            if name == s.inp and (blobs := q.get("blobs")):
                fixture["usesSource"] = [self.blob(s.directory / path) for path in blobs.values()]
            fixtures.append({"@id": root + "/input" + suffix, "port": ref(port["@id"]), **fixture})
        return {
            "@id": root,
            "@type": "QualificationCase",
            "component": ref(s.component),
            "componentGraph": ref(s.graph),
            "version": s.version,
            "target": "realization",
            "axis": q["axis"],
            "realization": "python",
            "expectedOutcome": "pass",
            "scope": {
                "@id": scope,
                "@type": ["FixedMaterialScope", self.scope],
                "version": s.version,
                "material": fixtures,
            },
            "goal": {
                "@id": root + "/goal",
                "scope": ref(scope),
                "acceptance": ref(self.claim),
                "outputPort": [ref(port["@id"]) for port in component["outputPort"]],
            },
            "checker": {"@id": oracle, "evidenceKind": "test", **checker},
            "oracle": {
                "@id": root + "/reference",
                "dct:description": case["basis"],
                **self.material(case["id"] + "-reference", case["expected"]),
            },
        }

    def document(self):
        s = self.s
        self.files.clear()
        spec = {key: s.spec[key] for key in (
            "component", "version", "title", "scope", "promise", "verification", "sources",
            "inputs", "outputs", "dependencies", "effect",
        )}
        if "assertions" in s.spec:
            spec["assertions"] = s.spec["assertions"]
        if s.execution["mode"] == "bound":
            checker = s.execution["checker"]
            spec["execution"] = {
                "mode": "bound", "function": "run", "source": self.blob(s.directory / "run.py")["@id"],
                "checker": {**checker, "source": self.blob(local_file(s.directory, checker["source"]))["@id"]},
            }
        document = authoring.draft(None, spec=spec)["document"]
        component = document["@graph"][0]
        component["rdfs:label"] = [s.spec["title"], s.key.replace("-", " ")]
        component["dct:source"] = self.blob(s.directory / "spec.json")
        if s.schema_files:
            component["usesSource"] = []
            for pin, path in sorted(s.schema_files.items()):
                source = self.blob(path)
                if source["@id"] != pin:
                    raise ValueError(f"Changed schema: {path}")
                component["usesSource"].append(source)
        component["realization"] = "python"
        if s.delivery:
            component["delivery"] = [self.delivery(k, v) for k, v in sorted(s.delivery.items())]
        if s.execution["mode"] == "process":
            self.process(document)
        terms = [
            {"@id": term, "@type": "owl:Class", "rdfs:subClassOf": ref(IAO)}
            for term in dict.fromkeys([self.scope, *(p["concept"] for p in s.spec["inputs"] + s.spec["outputs"])])
        ]
        terms[0]["rdfs:label"] = s.spec["scope"]
        document["@graph"].extend(terms)
        document["@graph"].extend(self.qualification(case, component) for case in s.cases)
        return document
