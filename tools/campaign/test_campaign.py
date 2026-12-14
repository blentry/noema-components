"""Contract, material closure and author-review regressions for campaign tools."""

import json
import shutil
import unittest
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock

from catalog import AUTHORING, BINDINGS, digest, load, raw, write
from declaration import Revision, objective
from noema import delivery, usage
from noema import graph_workspace as ws
from noema.knowledge import Facts
from pyoxigraph import NamedNode, Store
from qualify import connect, publish
from review import compare


class CampaignTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.authoring = self.root / "authoring"

    def copy(self, key, folder):
        (source,) = AUTHORING.glob(f"*/{key}/spec.json")
        target = self.authoring / "other" / folder
        shutil.copytree(source.parent, target)
        return target / "spec.json", json.loads(source.read_bytes())

    def documents(self, studies):
        return {k: Revision(s, studies, self.root / k).document() for k, s in studies.items()}

    def test_campaign_declares_one_revision_with_named_ports_and_pinned_dependencies(self):
        specs = [json.loads(p.read_bytes()) for p in AUTHORING.glob("*/*/spec.json")]
        graphs = {s["key"]: s["component"] + ":" + s["version"] for s in specs}
        self.assertEqual(len(graphs), len(specs))
        original = {p.parent.name for p in AUTHORING.glob("*/*/spec.json") if p.parents[1].name != "motion"}
        self.assertEqual(len(original), 63)
        cases = {p.parent.name: json.loads(p.read_bytes()) for p in AUTHORING.glob("*/*/cases.json")
                 if p.parent.name in original}
        self.assertEqual(sum(map(len, cases.values())), 129)
        for spec in specs:
            self.assertRegex(spec["version"], r"^6\.0\.[01]$", spec["key"])
            if spec["version"] == "6.0.1":
                self.assertIn({"component": spec["component"], "graph": spec["component"] + ":6.0.0"},
                              spec["compared"], spec["key"])
            if spec["key"] in original:
                self.assertEqual(spec["decision"]["choice"], "revise")
                self.assertIn({"component": spec["component"], "graph": spec["component"] + ":5.0.0"},
                              spec["compared"], spec["key"])
            self.assertIn(spec["effect"], ("pure", "read", "external", "delegated"))
            self.assertNotIn("input", spec)
            self.assertNotIn("output", spec)
            for ports in (spec["inputs"], spec["outputs"]):
                self.assertTrue(ports)
                self.assertEqual(len(ports), len({p["name"] for p in ports}))
            for dep, graph in spec["dependencies"].items():
                self.assertEqual(graph, graphs[dep])

    def test_every_declared_case_port_and_pin_is_generated(self):
        studies = load()
        self.assertEqual(
            {s.directory for s in studies.values()},
            {p.parent for p in AUTHORING.glob("*/*/cases.json")},
        )
        seen = set()
        for key, study in studies.items():
            with self.subTest(key=key):
                self.assertTrue(seen.issuperset(study.dependencies))
                seen.add(key)
                item = Revision(study, studies, self.root / key)
                document = item.document()
                self.assertEqual(raw(document), raw(item.document()))
                self.assertEqual(item.pins, set(study.spec["dependencies"].values()))
                nodes = document["@graph"]
                component = nodes[0]
                self.assertEqual(component["@id"], study.component)
                self.assertEqual(component["version"], study.version)
                self.assertEqual(component["claim"]["statement"], study.spec["promise"])
                self.assertEqual(
                    component["dct:source"]["@id"],
                    "urn:noema:blob:" + digest((study.directory / "spec.json").read_bytes()),
                )
                goal = objective(study, "urn:test:goal")["@graph"][0]
                for direction, role in (("input", "availablePort"), ("output", "requiredPort")):
                    declared = study.spec[direction + "s"]
                    ports = component[direction + "Port"]
                    self.assertEqual(len(ports), len(declared))
                    for contract, port in zip(declared, ports, strict=True):
                        self.assertEqual(port["concept"]["@id"], contract["concept"])
                        self.assertEqual(port["portName"], contract["name"])
                        self.assertEqual(
                            [{k: v for k, v in f.items() if k != "@id"} for f in port.get("field", [])],
                            contract.get("fields", []),
                        )
                    self.assertEqual(
                        [p["concept"]["@id"] for p in goal[role]],
                        [p["concept"] for p in declared if "projectFrom" not in p],
                    )
                self.assertEqual(
                    {node["@id"] for node in nodes if node.get("@type") == "QualificationCase"},
                    {study.case_id(c) for c in study.cases},
                )

    def test_every_usage_resolves_to_valid_fixed_inputs(self):
        studies = load()
        for key, study in studies.items():
            with self.subTest(key=key):
                revision = Revision(study, studies, self.root / key)
                data = revision.document()
                facts = Facts.from_quads(NamedNode(study.graph), ws.jsonld(data))
                component = NamedNode(study.component)
                examples = {e["case"]: e for e in usage.examples(facts, component)}
                self.assertEqual(examples.keys(), {study.case_id(c) for c in study.cases})
                for case in study.cases:
                    example = examples[study.case_id(case)]
                    self.assertEqual(example["basis"], [case["basis"]])
                    inputs = {name: json.loads(revision.files[ref.removeprefix("urn:noema:blob:")].read_bytes())
                              for name, ref in example["inputs"].items()}
                    self.assertEqual(raw(inputs), raw({"request": study.request(case), **case.get("inputs", {})}))
                    self.assertEqual(usage.check_inputs(facts, component, inputs), [])
                if "clarification" in study.spec:
                    fixture = json.loads((study.directory / "handoff.json").read_bytes())
                    self.assertEqual(usage.check_inputs(facts, component, {"request": fixture["request"]}), [])

    def test_offline_schema_pin_must_resolve_and_remain_fixed(self):
        self.copy("python-process-runner", "runner")
        path, spec = self.copy("heat-pump-control-policy", "policy")
        spec["inputs"][0]["schema"]["$ref"] = "urn:noema:blob:sha256:" + "1" * 64
        write(path, spec)
        with self.assertRaisesRegex(ValueError, "Missing pinned schema"):
            load(authoring=self.authoring)

    def test_early_motion_revision_never_references_a_later_stage(self):
        keys = ["motion-linear", "motion-rotary"]
        studies = load(keys[::-1])
        self.assertLess(list(studies).index(keys[0]), list(studies).index(keys[1]))
        report = compare(studies, self.documents(studies))
        self.assertNotIn(keys[1], raw(report[keys[0]]).decode())
        self.assertIn(studies[keys[0]].graph, {row["graph"] for row in report[keys[1]]["candidates"]})
        self.assertTrue(all(not item["missing"] for item in report.values()))

    def test_consumers_invoke_the_same_model_and_pin_only_its_export(self):
        consumers = ("car-cycle-energy", "railway-running-time")
        studies = load(consumers)
        model = studies["longitudinal-balance"]
        docs = self.documents(studies)
        shared = "longitudinal-balance/resources/balance.py"
        refs = []
        for key in (model.key, *consumers):
            nodes = {n["@id"].split("/workflow/")[-1]: n for n in docs[key]["@graph"]}
            configure = nodes["configure"]
            job = json.loads(configure["parameters"]["@value"])
            refs.append(job["resources"][shared])
            if key in consumers:
                self.assertNotIn("longitudinal-balance/resources/model.json", job["resources"])
                self.assertEqual(nodes["invoke-balance"]["usesGraph"]["@id"], model.graph)
                self.assertIn(
                    ("balance", "balance"),
                    [(p["portName"], p["dataKey"]) for p in configure["input"]],
                )
        self.assertEqual(
            refs,
            [
                {
                    "@id": "urn:noema:blob:"
                    + digest((model.directory / "resources/balance.py").read_bytes())
                }
            ]
            * 3,
        )

    def test_effects_include_checks_and_pin_each_delegated_program(self):
        studies = load()
        runner = studies["python-process-runner"]
        expected = {
            runner.key: "delegated",
            "ifc-space-inventory": "read",
            "boptest-building-energy-closed-loop": "read",
            "engineering-study": "external",
            "roman-local-service": "external",
            "python-offline-product": "external",
        }
        for key, doc in self.documents(studies).items():
            study = studies[key]
            component, *nodes = doc["@graph"]
            self.assertEqual(component["effect"], expected.get(key, "pure"), key)
            checker = component["claim"]["checker"]
            effect = expected.get(key, "pure") if key in {
                "ifc-space-inventory", "boptest-building-energy-closed-loop", "python-offline-product"
            } else "pure"
            self.assertEqual(checker["effect"], effect, key)
            delegated = []
            for node in nodes:
                kind = node.get("@type")
                if kind == "QualificationCase":
                    self.assertEqual(node["checker"]["effect"], "pure", key)
                if kind == "Bound":
                    self.assertIn(node["effect"], ("pure", "read", "delegated"), node["@id"])
                if kind != "Invoke":
                    continue
                target = node["usesGraph"]["@id"]
                if target == runner.graph:
                    delegated.append(node["delegatedSource"])
                    actual = "pure" if key == "engineering-study" else component["effect"]
                    self.assertEqual(node["effect"], actual, key)
                else:
                    self.assertNotIn("delegatedSource", node)
                    callee = next(s for s in studies.values() if s.graph == target)
                    self.assertEqual(node["effect"], callee.spec["effect"], key)
            if study.execution["mode"] == "process":
                configure = next(n for n in nodes if n["@id"].endswith("/configure"))
                entry = json.loads(configure["parameters"]["@value"])["entry"]
                self.assertEqual(delegated, [entry], key)
                self.assertEqual(entry["@id"], "urn:noema:blob:" + digest((study.directory / "run.py").read_bytes()))

    def test_process_cannot_hide_external_checker_or_be_a_delegated_runner(self):
        self.copy("python-process-runner", "executor")
        path, spec = self.copy("battery-dispatch", "solver")
        for change in ({"checkerEffect": "external"}, {"effect": "delegated"}):
            write(path, dict(spec, execution=spec["execution"] | change))
            with self.assertRaisesRegex(ValueError, "effect"):
                load(authoring=self.authoring)

    async def test_advance_rechecks_the_same_point_after_a_counterexample_arrives(self):
        from study import advance
        from water_study import LINEAR, MATH, MODEL, POINT, PROOF

        studies = load(["finite-linear-proof"])
        examples = {c["id"]: c for c in studies["finite-linear-proof"].cases}
        initial = examples["feasible-without-bound"]
        amended = examples["strict-counterexample"]
        facts = {MODEL: initial["request"], POINT: initial["inputs"]["candidate"]}
        change = {POINT: amended["inputs"]["candidate"]}
        library = self.root / "library"
        first, second = (self.root / "counterexample" / name for name in ("before", "after"))
        async with connect(self.root, library, self.root / "workspace") as call:
            await call("open-project")
            for key, study in studies.items():
                revision = Revision(study, studies, self.root / key)
                doc = revision.document()
                for path in revision.files.values():
                    await call("blob", file=str(path))
                await call("publish", kind="knowledge", document=doc)
            before, run1 = await advance(
                call, first, facts, target=PROOF, decide=MATH,
                methods={LINEAR: "Check the point and competing witness with exact rational arithmetic."},
            )
            after, run2 = await advance(call, second, change, prior=before)
            self.assertIsNone(run1["accepted"])
            self.assertIsNone(run2["accepted"])  # The relaxation bound still lacks a dual.
            answers = [{a["relation"].rsplit(":", 1)[-1]: a for a in r["decisions"]} for r in (run1, run2)]
            for relation, values in (("optimal", ["unknown", "fail"]), ("feasible", ["pass", "pass"])):
                pair = [a[relation] for a in answers]
                self.assertEqual([a["verdict"] for a in pair], values)
                self.assertEqual(pair[0]["proposition"], pair[1]["proposition"])
                self.assertTrue(all(a["evidence"] for a in pair))
            self.assertNotEqual(answers[0]["cost-consistent"]["proposition"],
                                answers[1]["cost-consistent"]["proposition"])
            self.assertEqual(run2["data"][PROOF]["value"]["optimal"], amended["expected"]["optimal"])
            request = json.loads((second / "request.json").read_bytes())
            self.assertEqual(request, {"request": "counterexample/after", "base": before["receipt"], "change": change})
            self.assertEqual(await call("advance", **request), json.loads((second / "advance.json").read_bytes()))

        other = self.root / "recipient"
        other.mkdir()
        async with connect(other, other / "library", other / "workspace") as call:
            await call("import-bundle", directory=str(second / "evidence"))
            for folder, receipt in ((first, before), (second, after)):
                records = await call("inspect", receipt=receipt["receipt"], view="records")
                self.assertEqual(records, json.loads((folder / "records.json").read_bytes()))

    def test_binding_and_environment_follow_declaration_across_directories(self):
        self.copy("python-process-runner", "executor")
        path, spec = self.copy("battery-dispatch", "unrelated")
        spec["key"] = "example"
        spec["execution"]["python"] = "profile:declared"
        spec["execution"]["packages"] = {"distribution": "4.2"}
        write(path, spec)
        studies = load(["example"], authoring=self.authoring)
        doc = self.documents(studies)["example"]
        job = next(n for n in doc["@graph"] if n["@id"].endswith("/configure"))
        config = json.loads(job["parameters"]["@value"])
        self.assertEqual(config["path"], "example/run.py")
        for field in ("python", "packages"):
            self.assertEqual(config[field], spec["execution"][field])

    def test_standalone_delivery_exposes_pinned_entry_environment_and_license(self):
        studies = load(["longitudinal-balance"])
        study = studies["longitudinal-balance"]
        graph = Store()
        graph.extend(ws.jsonld(self.documents(studies)[study.key]))
        (item,) = delivery.offerings(Facts(graph, study.graph), NamedNode(study.component))
        self.assertEqual(item["entry"], "longitudinal-balance/run.py")
        self.assertEqual(item["function"], "run")
        self.assertEqual(item["license"], "longitudinal-balance/LICENSE")
        self.assertEqual(item["implementation"], study.graph + "/delivery/balance")
        self.assertEqual(item["environment"]["python"], "3.12.3")
        self.assertEqual(item["resources"][item["license"]], digest((study.directory / "LICENSE").read_bytes()))
        run = run_path(study.directory / "run.py")["run"]
        result = run({"request": study.request(study.cases[0])}, {})["result"]
        self.assertEqual(result["source"]["origin"], item["implementation"])

    def test_feedback_cases_pin_current_policy_deliveries(self):
        loop = "boptest-building-energy-closed-loop"
        studies = load([loop])
        assets = studies[loop].directory / "resources"
        controllers = json.loads((assets / "SOURCES.json").read_bytes())["controllers"]
        for line in (assets / "SHA256SUMS").read_text().splitlines():
            pin, filename = line.split(maxsplit=1)
            self.assertEqual(digest((assets / filename).read_bytes()), "sha256:" + pin)
        for case, kind in zip(studies[loop].cases, ("control", "threshold"), strict=True):
            policy = studies[f"heat-pump-{kind}-policy"]
            selected = controllers[policy.graph + "/delivery/policy"]
            self.assertEqual(selected["entry"], policy.key + "/run.py")
            self.assertEqual(selected["digest"], case["inputs"]["policy"]["digest"])
            self.assertEqual(case["inputs"]["policy"], {
                "implementation": policy.graph + "/delivery/policy",
                "digest": digest((policy.directory / "run.py").read_bytes()),
            })

    def test_checked_assertion_is_compiled_with_the_native_graph(self):
        path, spec = self.copy("requirements-trace", "relation")
        spec["assertions"] = [{
            "relation": "urn:example:complete",
            "arguments": {"requirements": "request"},
            "scope": "urn:example:scope",
            "output": spec["outputs"][0]["name"],
            "pointer": "/value/decision",
        }]
        write(path, spec)
        document = self.documents(load(authoring=self.authoring))[spec["key"]]
        component = document["@graph"][0]
        self.assertEqual(json.loads(component["assertions"]["@value"]), spec["assertions"])
        self.assertIn("requiresCheck", component)

    def test_linear_decisions_distinguish_the_point_from_proof_material(self):
        folder = AUTHORING / "earth/finite-linear-proof"
        by_relation = {
            item["relation"].rsplit(":", 1)[-1]: item["arguments"]
            for item in json.loads((folder / "spec.json").read_bytes())["assertions"]
        }
        for relation in ("feasible", "optimal"):
            self.assertEqual(by_relation[relation], {
                "model": "request", "candidate": {"port": "candidate", "pointer": "/point"}
            })
        for relation in ("cost-consistent", "relaxation-bound"):
            self.assertEqual(by_relation[relation], {"model": "request", "candidate": "candidate"})
        self.assertEqual(by_relation["integer-cost"], {"model": "request"})

    def test_fixed_case_pins_and_returns_all_inputs_for_rechecking(self):
        studies = load(["scientific-instrument"])
        study = studies["scientific-instrument"]
        example = study.cases[0]
        inputs = {"request": study.request(example), **example["inputs"]}
        receipt = {"result": {"result": {}}, "environment": {}}
        deliver = run_path(BINDINGS / "prepare.py")["deliver"]
        report = deliver({**inputs, "receipt": receipt}, {"scope": "test"})["report"]
        self.assertEqual(report["inputs"], example["inputs"])
        self.assertEqual(report["request"], inputs["request"])
        with self.assertRaisesRegex(ValueError, "additional input"):
            study.request(dict(example, inputs={"model": example["inputs"]["model"]}))
        doc = self.documents(studies)[study.key]
        case = next(n for n in doc["@graph"] if n["@id"] == study.case_id(example))
        materials = {m["port"]["@id"]: m["source"]["@id"] for m in case["scope"]["material"]}
        self.assertEqual(materials, {
            study.graph + "/in/" + name: "urn:noema:blob:" + digest(raw(value))
            for name, value in inputs.items()
        })

    def test_dependency_identity_cycle_and_missing_exports(self):
        self.copy("python-process-runner", "executor")
        path, spec = self.copy("railway-running-time", "consumer")
        upstream, model = self.copy("longitudinal-balance", "producer")
        spec["dependencies"][model["key"]] = "urn:test:stale"
        write(path, spec)
        with self.assertRaisesRegex(ValueError, "needs urn:test:stale"):
            load(authoring=self.authoring)
        spec["dependencies"][model["key"]] = model["component"] + ":" + model["version"]
        write(path, spec)
        model["dependencies"][spec["key"]] = spec["component"] + ":" + spec["version"]
        write(upstream, model)
        with self.assertRaisesRegex(ValueError, "cycle"):
            load(authoring=self.authoring)
        del model["dependencies"][spec["key"]]
        del model["exports"]
        write(upstream, model)
        with self.assertRaisesRegex(ValueError, "Undeclared export"):
            load(authoring=self.authoring)

    def test_identity_and_case_bytes_are_checked(self):
        self.copy("python-process-runner", "first")
        path, spec = self.copy("python-process-runner", "second")
        spec["key"] = "copy"
        write(path, spec)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            load(authoring=self.authoring)
        spec["component"] = "urn:test:copy"
        write(path, spec)
        write(path.parent / "resources/entry.py", {})
        with self.assertRaisesRegex(ValueError, "differs from"):
            load(authoring=self.authoring)

    async def test_same_output_needs_an_explicit_comparison_in_both_directions(self):
        first_path, first = self.copy("requirements-trace", "first")
        second_path, second = self.copy("requirements-trace", "second")
        second.update(key="peer", component="urn:test:peer", compared=[])
        second["decision"].update(
            choice="complement", reason="Compare both implementations with a fixed fixture."
        )
        write(second_path, second)
        studies = load(authoring=self.authoring)
        report = compare(studies, self.documents(studies))
        for owner, peer, path in ((first, second, first_path), (second, first, second_path)):
            candidate = {
                "component": peer["component"],
                "graph": peer["component"] + ":" + peer["version"],
            }
            self.assertEqual(report[owner["key"]]["missing"], [candidate])
            owner["compared"].append(candidate)
            write(path, owner)
        studies = load(authoring=self.authoring)
        documents = self.documents(studies)
        self.assertTrue(all(not entry["missing"] for entry in compare(studies, documents).values()))
        library = self.root / "library"
        async with connect(self.root, library, self.root / "workspace") as call:
            admitted = []
            for key, study in studies.items():
                revision = Revision(study, studies, self.root / key)
                revision.document()
                for path in revision.files.values():
                    await call("blob", file=str(path))
                receipt = await publish(call, study, documents[key])
                self.assertEqual(receipt, await publish(call, study, documents[key]))
                self.assertEqual(receipt["compared"], admitted)
                admitted.append({"component": study.component, "graph": study.graph})
        manifest = json.loads((library / "library.json").read_bytes())
        self.assertEqual(manifest["format"], 2)
        for entry in manifest["revisions"]:
            self.assertEqual(entry["admission"]["decision"], next(
                s.decision for s in studies.values() if s.graph == entry["graph"]
            ))
        self.assertEqual(compare(studies, documents), compare(studies, documents, library))

    async def test_preview_must_match_exact_candidate_and_commit(self):
        study = load(["requirements-trace"])["requirements-trace"]
        candidate = dict(study.spec["compared"][0], component="urn:test:another")
        registration = {"graph": study.graph, "kind": "knowledge", "digest": "draft"}
        preview = {
            **registration,
            "preview": True,
            "status": "preview",
            "review": "snapshot",
            "reuse_candidates": [candidate],
        }
        call = AsyncMock(side_effect=[registration, preview])
        with self.assertRaisesRegex(RuntimeError, "comparison needed"):
            await publish(call, study, {})
        self.assertEqual([item.args[0] for item in call.await_args_list], ["publish", "admit"])
        self.assertEqual(call.await_args_list[0].kwargs, {"kind": "knowledge", "document": {}})
        self.assertEqual(call.await_args_list[1].kwargs, {"graph": study.graph, "preview": True})
        preview["reuse_candidates"] = []
        call = AsyncMock(side_effect=[registration, preview, dict(preview, review="changed")])
        with self.assertRaisesRegex(RuntimeError, "changed"):
            await publish(call, study, {})
        self.assertEqual(call.await_args.kwargs["decision"], study.spec["decision"])


if __name__ == "__main__":
    unittest.main()
