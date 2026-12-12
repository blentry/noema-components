"""Construct one reviewed RDF revision per reusable delivery, with named fixed cases."""

from pathlib import Path

from catalog import (
    BINDINGS,
    BUILDING,
    COMPARISONS,
    ECG,
    GRID,
    MEASURES,
    RUNNER,
    STUDY,
    TRACE,
    digest,
    raw,
)

NAMESPACE = "https://w3id.org/noema/"
CONTEXT = {
    "@vocab": NAMESPACE,
    "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "owl": "http://www.w3.org/2002/07/owl#",
    "dct": "http://purl.org/dc/terms/",
}
IAO = "http://purl.obolibrary.org/obo/IAO_0000030"
JSON_TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#JSON"


def ref(name):
    return {"@id": name}


def literal(obj):
    return {"@type": JSON_TYPE, "@value": raw(obj).decode()}


def graph(name, nodes):
    return {"@context": CONTEXT, "@id": name, "@graph": nodes}


def port(study, direction, root):
    output = direction == "out"
    name = study.out if output else "request"
    node = {
        "@id": root + "/" + direction,
        "@type": "Port",
        "portName": name,
        "concept": ref(study.output if output else study.input),
        "resource": "information",
        "valueType": "object",
        "encoding": "json",
    }
    if output and study.key in MEASURES:
        pointer, unit = MEASURES[study.key]
        node["field"] = {
            "@id": node["@id"] + "/field",
            "pointer": pointer,
            "unitCode": unit,
            "valueType": "number",
        }
    return node


def objective(study, iri):
    return graph(
        iri,
        [
            {
                "@id": iri + "/goal",
                "@type": "Goal",
                "title": study.spec["title"],
                "requires": ref(study.output),
                "available": ref(study.input),
                "availablePort": port(study, "in", iri),
                "requiredPort": port(study, "out", iri),
            }
        ],
    )


def mapping(state, direction, bindings):
    return [
        {
            "@id": state + "/" + direction + "/" + local,
            "portName": local,
            "dataKey": key,
        }
        for local, key in bindings.items()
    ]


class Revision:
    def __init__(self, study, catalog, folder):
        self.s = study
        self.catalog = catalog
        self.folder = folder
        self.files = {}
        self.steps = []
        self.pins = set()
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
        path.write_bytes(raw(data))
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

    def step(self, name, state, inputs=None, outputs=None, **fields):
        iri = self.s.graph + "/workflow/" + name
        node = {"@id": iri, "@type": state, **fields}
        if inputs:
            node["input"] = mapping(iri, "input", inputs)
        if outputs:
            node["output"] = mapping(iri, "output", outputs)
        if self.steps:
            self.steps[-1]["next"] = ref(iri)
        self.steps.append(node)
        return iri

    def invoke(self, name, key, request, target):
        child = self.catalog[key]
        self.pins.add(child.graph)
        self.step(
            name,
            "Invoke",
            {"request": request},
            {child.out: target},
            invokes=ref(child.component),
            usesGraph=ref(child.graph),
        )

    def dependencies(self):
        s = self.s
        args = {"request": "request"}
        if s.key == STUDY:
            self.step(
                "clarity",
                "Bound",
                args,
                {"waiting": "waiting"},
                source=self.blob(s.directory / "prepare.py"),
                function="clarity",
            )
            self.step("gate", "Guard", guardKey="waiting", equals=True)
            gate = self.steps[-1]
            self.step(
                "question",
                "External",
                resultKey="answer",
                question="请给出标为待澄清的需求 ID、可观察的验收条件以及对应的量值约束和依据。",
            )
            gate["then"] = gate.pop("next")
            self.step(
                "clarify",
                "Bound",
                {"request": "request", "answer": "answer"},
                {"request": "request"},
                source=self.blob(s.directory / "prepare.py"),
                function="clarify",
            )
            gate["else"] = ref(s.graph + "/workflow/prepare-matrix")
        for alias, key in s.chain:
            adapter = s.directory / "prepare.py"
            function = "run"
            options = {}
            if s.key == BUILDING:
                adapter, function = self.helper, "select"
                options["parameters"] = literal({"fields": ["ifc_path"]})
            elif s.key == "roman-local-service":
                function = alias
            elif s.key == GRID:
                function = "battery" if alias == "dispatch" else alias
            elif s.key == ECG:
                adapter, function = self.helper, "acquisition"
            self.step(
                "prepare-" + alias,
                "Bound",
                args,
                {"request": alias + "-input"},
                function=function,
                source=self.blob(adapter),
                **options,
            )
            self.invoke("invoke-" + alias, key, alias + "-input", alias + "-report")
            if key == TRACE:
                args[alias] = alias + "-report"
            else:
                self.step(
                    "receive-" + alias,
                    "Bound",
                    {"report": alias + "-report"},
                    {"value": alias},
                    source=self.blob(self.helper),
                    function="unwrap",
                )
                args[alias] = alias
        if s.key == ECG:
            self.step(
                "front-end-input",
                "Bound",
                args,
                {"request": "window"},
                source=self.blob(self.helper),
                function="condition",
            )
            return {"request": "window"}
        return args

    def workflow(self):
        s = self.s
        criterion = self.claim + "/criterion"
        args = self.dependencies()
        if s.key in (TRACE, RUNNER):
            self.step(
                "execute",
                "Bound",
                args,
                {s.out: s.out},
                source=self.blob(s.directory / "run.py"),
            )
            checker = s.directory / ("oracle.py" if s.key == TRACE else "check.py")
            binding = {"source": self.blob(checker)}
        else:
            resources = s.resources.copy()
            if s.key == BUILDING:
                # This feedback loop is a single FMI simulation. Pin the actual policy and plant.
                for project, pattern in [
                    ("heat-pump-control-policy", "run.py"),
                    ("boptest-heat-pump-simulation", "resources/*.fmu"),
                    ("boptest-heat-pump-simulation", "resources/*.tar.bz2"),
                ]:
                    for f in (s.directory.parent / project).glob(pattern):
                        resources["../" + str(f.relative_to(s.directory.parent))] = f
            job = s.runtime()
            job["path"] = s.key + "/run.py"
            job["entry"] = self.blob(s.directory / "run.py")
            job["resources"] = {
                str(Path(s.key, path))
                if not path.startswith("../")
                else path[3:]: self.blob(asset)
                for path, asset in resources.items()
            }
            self.step(
                "configure",
                "Bound",
                args,
                {"job": "job"},
                source=self.blob(self.helper),
                parameters=literal(job),
            )
            self.invoke("solve", RUNNER, "job", "receipt")
            self.step(
                "deliver",
                "Bound",
                {"request": args["request"], "receipt": "receipt"},
                {"report": "report"},
                source=self.blob(self.helper),
                function="deliver",
                parameters=literal({"scope": self.scope}),
            )
            check_files = {
                k: f
                for k, f in s.resources.items()
                if not k.endswith((".fmu", ".tar.bz2"))
            }
            check_files["criterion.py"] = s.directory / "check.py"
            binding = {
                "source": self.blob(BINDINGS / "check.py"),
                "parameters": literal({"scope": self.scope, "profile": s.profile}),
                "resource": self.assets(criterion, check_files),
            }
        verification = self.step(
            "verify",
            "Check",
            {"request": args["request"], s.out: s.out},
            claim=ref(self.claim),
        )
        self.step("complete", "Final")
        return verification, {
            "@id": criterion,
            "function": "check",
            "evidenceKind": "test",
            **binding,
        }

    def qualification(self, case):
        s = self.s
        root = s.case_id(case)
        scope = root + "/scope"
        oracle = root + "/oracle"
        params = {k: case[k] for k in ("atol", "rtol") if k in case}
        if s.key in (TRACE, RUNNER):
            checker = {
                "source": self.blob(
                    s.directory
                    / ("qualification_oracle.py" if s.key == TRACE else "oracle.py")
                ),
                "function": "compare" if s.key == TRACE else "check",
            }
        else:
            params.update(
                case_scope=scope,
                comparison=COMPARISONS.get(s.key, s.key),
                acquisition=s.key == ECG,
            )
            checker = {
                "source": self.blob(BINDINGS / "reference.py"),
                "function": "check",
                "parameters": literal(params),
                "module": {
                    "@id": oracle + "/module",
                    "name": "comparator",
                    "source": self.blob(s.directory / "oracle.py"),
                },
            }
            if s.key in {
                "car-cycle-energy",
                "ship-loading-hydrostatics",
                "survey-data-product",
                "digit-centroid-model",
            }:
                checker["resource"] = self.assets(oracle, s.resources)
        fixture = self.material(case["id"] + "-input", s.request(case))
        if s.key == RUNNER:
            fixture["usesSource"] = self.blob(s.directory / "resources/entry.py")
        return {
            "@id": root,
            "@type": "QualificationCase",
            "component": ref(s.component),
            "componentGraph": ref(s.graph),
            "version": s.version,
            "target": "realization",
            "axis": "integration" if s.chain else "verification",
            "realization": "python",
            "expectedOutcome": "pass",
            "scope": {
                "@id": scope,
                "@type": ["FixedMaterialScope", self.scope],
                "version": s.version,
                "material": {
                    "@id": root + "/input",
                    "port": ref(s.graph + "/in"),
                    **fixture,
                },
            },
            "goal": {
                "@id": root + "/goal",
                "scope": ref(scope),
                "acceptance": ref(self.claim),
                "outputPort": ref(s.graph + "/out"),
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
        check, binding = self.workflow()
        pins = [ref(name) for name in sorted(self.pins)]
        fields = {"usesGraph": pins} if pins else {}
        terms = [
            {"@id": term, "@type": "owl:Class", "rdfs:subClassOf": ref(IAO)}
            for term in (self.scope, s.input, s.output)
        ]
        terms[0]["rdfs:label"] = s.spec["scope"]
        specification = self.blob(s.directory / "spec.json")
        return graph(
            s.graph,
            [
                {
                    "@id": s.component,
                    "@type": "Component",
                    "version": s.version,
                    "rdfs:label": [s.spec["title"], s.key.replace("-", " ")],
                    "description": s.spec["scope"],
                    "realization": "python",
                    "dct:source": specification,
                    "entry": ref(self.steps[0]["@id"]),
                    "requiresCheck": ref(check),
                    "requires": ref(s.input),
                    "provides": ref(s.output),
                    "inputPort": port(s, "in", s.graph),
                    "outputPort": port(s, "out", s.graph),
                    "scope": ref(self.scope),
                    "claim": {
                        "@id": self.claim,
                        "@type": "Claim",
                        "statement": s.spec["promise"],
                        "verificationMethod": s.spec["verification"],
                        "scope": ref(self.scope),
                        "evidenceKind": "test",
                        "minGrade": 2,
                        "checker": binding,
                    },
                    **fields,
                },
                {"@id": s.graph, **fields},
                *terms,
                *self.steps,
                *(self.qualification(case) for case in s.cases),
            ],
        )
