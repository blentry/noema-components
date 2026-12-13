"""Contract, material closure and author-review regressions for campaign tools."""

import json
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock

from catalog import AUTHORING, BINDINGS, digest, load, raw, write
from runpy import run_path
from declaration import Revision, objective
from noema import delivery, graph_workspace as ws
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
        graphs = {s["key"]: s["component"] + ":3.0.0" for s in specs}
        self.assertEqual(len(graphs), len(specs))
        self.assertGreaterEqual(len(graphs), 52)
        for spec in specs:
            self.assertEqual(spec["version"], "3.0.0", spec["key"])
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
            for key, study in studies.items():
                revision = Revision(study, studies, self.root / key)
                revision.document()
                for path in revision.files.values():
                    await call("blob", file=str(path))
                receipt = await publish(call, study, documents[key])
                self.assertEqual(receipt, await publish(call, study, documents[key]))
        self.assertEqual(receipt["compared"], second["compared"])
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
