"""Current authoring, source preservation, publication and qualification tests."""

from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from audit_qualification import audit
from build_library import ROOT, build, declarations
from noema import api, components, drivers
from noema.compiler import compile_component
from noema.model import canonical, digest
from qualify_library import configure_runtimes, qualify, runtime_argument
from seal import seal
from verify_publication import verify


class SourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.authored = declarations(ROOT / "authoring")

    def test_owl_source_regressions_select_the_semantic_runtime(self):
        path = ROOT / "authoring/semantics/owl2dl-inference/component.json"
        definition = components.load(path).definition
        self.assertEqual(definition["metadata"]["regression"]["profile"], "semantic")
        self.assertTrue(all(step["driver"]["runtime"] == "profile:semantic"
                            for step in definition["process"] if step["op"] == "run"))

    def test_all_revisions_and_scientific_fixtures_are_preserved(self):
        self.assertEqual(len(self.authored), 69)
        self.assertEqual(
            sum(
                len(component.definition["cases"])
                for _, component in self.authored.values()
            ),
            138,
        )
        for path, component in self.authored.values():
            fixtures = json.loads(path.with_name("cases.json").read_bytes())
            cases = component.definition["cases"]
            self.assertEqual(
                [case["id"] for case in cases], [case["id"] for case in fixtures]
            )
            for case, fixture in zip(cases, fixtures, strict=True):
                with self.subTest(component=component.id, case=case["id"]):
                    self.assertEqual(case["basis"], fixture["basis"])
                    parameters = case["checker"]["parameters"]
                    self.assertEqual(parameters["reference"], fixture["expected"])
                    for field in ("atol", "rtol"):
                        if field in fixture:
                            self.assertEqual(parameters[field], fixture[field])
                    self.assertEqual(
                        case["inputs"].get("request", {}),
                        parameters["inputs"].get("request", {}),
                    )
                    expected_request = {**fixture["request"], **fixture.get("parameters", {})}
                    if "entry_source" in expected_request:
                        expected_request["entry_source"] = {"artifact": expected_request["entry_source"]}
                    self.assertEqual(case["inputs"]["request"], expected_request)
                    for name, value in fixture.get("inputs", {}).items():
                        self.assertEqual(case["inputs"][name], value)

    def test_every_case_executes_an_actual_oracle(self):
        for _, component in self.authored.values():
            for case in component.definition["cases"]:
                driver = case["checker"]
                with self.subTest(component=component.id, case=case["id"]):
                    self.assertEqual(driver["kind"], "python")
                    self.assertIn(driver["source"], component.assets)
                    self.assertNotIn("expected", case)
                    if driver["source"] == "_drivers/qualification.py":
                        self.assertEqual(
                            driver["modules"],
                            {
                                component.definition["metadata"]["key"]
                                + "/comparator.py": "oracle.py"
                            },
                        )
                        self.assertIn("oracle.py", component.assets)

    def test_references_are_not_added_to_the_main_scientific_driver(self):
        _, component = self.authored["urn:noema:component:energyplus-5zone-annual"]
        solve = next(
            step for step in component.definition["process"] if step["id"] == "solve"
        )
        self.assertNotIn(
            "resources/derived-reference.json",
            solve["driver"].get("resources", {}).values(),
        )
        self.assertNotIn("oracle.py", solve["driver"].get("modules", {}).values())

    def test_nested_calls_and_projected_outputs_use_explicit_bindings(self):
        _, component = self.authored["urn:noema:component:storage-inverter-grid"]
        calls = [
            step for step in component.definition["process"] if step["op"] == "call"
        ]
        self.assertEqual(
            [step["component"] for step in calls],
            [
                "battery-dispatch",
                "inverter-capability-limit",
                "ac-grid-storage-power-flow",
            ],
        )
        self.assertEqual(
            component.outputs["exchange"]["binding"],
            {"step": "solve", "pointer": "/result/exchange"},
        )
        self.assertEqual(
            component.outputs["tariff"]["binding"],
            {"step": "solve", "pointer": "/result/tariff"},
        )

    def test_business_assertions_preserve_outcomes_without_mandating_pass(self):
        _, component = self.authored["urn:noema:component:water-price-proof"]
        claims = component.definition["claims"]
        self.assertEqual(claims[0]["checks"], ["invariant"])
        self.assertTrue(all(claim.get("required") is False for claim in claims[1:]))
        self.assertTrue(all(claim["checks"] == ["invariant"] for claim in claims[1:]))
        self.assertEqual(
            claims[-1]["result"], {"step": "solve", "pointer": "/result/optimal"}
        )


class PublicTests(unittest.TestCase):
    def test_explicit_interpreter_is_registered_in_the_qualification_project(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            api.open_project(temporary)
            selected = dict([runtime_argument(f"semantic={sys.executable}")])
            self.assertEqual(configure_runtimes(project, None, runtimes=selected), selected)
            actual = json.loads((project / ".noema/runtimes.json").read_bytes())
            self.assertEqual(actual["semantic"]["python"], sys.executable)

    def test_clone_matches_a_fresh_build_including_studies_and_methods(self):
        with tempfile.TemporaryDirectory() as temporary:
            library = Path(temporary)
            built = build(library, include_studies=True, include_semantics=True, include_methods=True)
            self.assertEqual((built["revisions"], built["cases"]), (81, 154))
            self.assertEqual((library / "library.json").read_bytes(), (ROOT / "library.json").read_bytes())
            self.assertEqual(verify(ROOT), verify(library))

    def test_build_preserves_a_dependency_free_authored_revision(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "authoring/example/identity/component.json"
            source.parent.mkdir(parents=True)
            definition = {
                "format": "noema.component/1",
                "id": "urn:fixture:identity",
                "version": "1",
                "title": "Identity",
                "scope": "One explicitly supplied integer",
                "inputs": {
                    "x": {
                        "concept": "urn:fixture:integer",
                        "schema": {"type": "integer"},
                    }
                },
                "outputs": {
                    "x": {
                        "concept": "urn:fixture:integer",
                        "schema": {"type": "integer"},
                        "binding": {"input": "x"},
                    }
                },
                "process": [],
            }
            source.write_bytes(canonical(definition))
            authored = components.load(source)
            report = build(root / "library", authoring=root / "authoring")
            self.assertEqual(report["components"][0]["revision"], authored.revision)
            published = components.resolve(
                {"id": authored.id, "revision": authored.revision}, [root / "library"]
            )
            self.assertEqual(published.definition, authored.definition)

    def test_current_library_build_and_qualification_are_idempotent(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            library = root / "library"
            result = build(library, selected=["car-cycle-energy", "requirements-trace"])
            self.assertEqual((result["revisions"], result["cases"]), (3, 6))
            self.assertEqual(
                result,
                build(library, selected=["car-cycle-energy", "requirements-trace"]),
            )
            for entry in components.discover([library])["items"]:
                current = components.resolve(
                    {"id": entry["id"], "revision": entry["revision"]}, [library]
                )
                compile_component(current, [library])
                self.assertTrue(
                    all(
                        isinstance(value, dict) and set(value) == {"id", "revision"}
                        for value in current.definition.get("dependencies", {}).values()
                    )
                )
            report = qualify(root / "project", library)
            self.assertTrue(report["passed"], report)
            self.assertEqual(report["cases"], 6)
            for entry in report["components"]:
                for case in entry["cases"]:
                    self.assertTrue(case["integrity"]["ok"])
                    self.assertGreater(case["integrity"]["verified_steps"], 0)
            self.assertEqual(report, qualify(root / "project", library))
            self.assertEqual(audit(library, root / "project")["cases"], 6)
            db = sqlite3.connect(root / "project/.noema/ledger.sqlite3")
            try:
                run_id = report["components"][0]["cases"][0]["run"]
                original = db.execute("SELECT detail FROM events WHERE run_id=? AND kind='program_pinned'",
                                      (run_id,)).fetchone()[0]
                pin = json.loads(original)
                snapshot = json.loads((root / "project/.noema/objects" / pin["record"][7:]).read_bytes())
                for invalid in (None, {"unknown": {"inputs": {}, "outputs": {}}}):
                    altered = deepcopy(snapshot)
                    if invalid is None:
                        altered.pop("mappings")
                    else:
                        altered["mappings"] = invalid
                    raw = canonical(altered)
                    reference = digest(raw)
                    (root / "project/.noema/objects" / reference[7:]).write_bytes(raw)
                    with db:
                        db.execute("UPDATE events SET detail=? WHERE run_id=? AND kind='program_pinned'",
                                   (canonical({**pin, "record": reference}).decode(), run_id))
                    with self.assertRaisesRegex(ValueError, "mappings|fingerprint"):
                        audit(library, root / "project")
                with db:
                    db.execute("UPDATE events SET detail=? WHERE run_id=? AND kind='program_pinned'",
                               (original, run_id))
                self.assertEqual(audit(library, root / "project")["cases"], 6)
                with db:
                    db.execute("DELETE FROM events WHERE run_id=? AND kind='qualification_observed'",
                               (report["components"][0]["cases"][0]["run"],))
            finally:
                db.close()
            with self.assertRaisesRegex(ValueError, "oracle"):
                audit(library, root / "project")

    def test_oracle_sensitivity_and_original_input_identity_are_enforced(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = ROOT / "authoring/transport/longitudinal-balance/component.json"
            component = components.load(source)
            case = component.definition["cases"][0]
            run = api.advance(
                str(root),
                request="sensitivity",
                component=str(source),
                inputs=case["inputs"],
                detail=True,
            )
            self.assertEqual(run["status"], "completed")
            self.assertTrue(run["acceptance"]["accepted"])

            def observe(checker):
                return drivers.execute(
                    checker,
                    run["outputs"],
                    directory=source.parent,
                    project_root=root,
                    read={}.get,
                    write=digest,
                )["value"]

            self.assertIs(observe(case["checker"]), True)
            changed = deepcopy(case["checker"])
            changed["parameters"]["reference"] = {"invalid": 1}
            self.assertIs(observe(changed), False)
            changed = deepcopy(case["checker"])
            changed["parameters"]["inputs"]["request"]["mass_kg"] += 1
            self.assertIs(observe(changed), False)

    def test_explicit_delivery_files_have_verifiable_digests(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            result = build(root / "library", selected=["longitudinal-balance"])
            entry = result["components"][0]
            component = components.resolve(
                {"id": entry["id"], "revision": entry["revision"]}, [root / "library"]
            )
            manifest = components.delivery(
                component,
                root / "delivery",
                group="balance",
                libraries=[root / "library"],
            )
            for relative, expected in manifest["files"].items():
                self.assertEqual(
                    digest((root / "delivery" / relative).read_bytes()), expected
                )
            self.assertEqual(
                json.loads((root / "delivery/delivery.json").read_bytes()), manifest
            )
            self.assertEqual(
                canonical(manifest), (root / "delivery/delivery.json").read_bytes()
            )

    def test_seal_copies_only_published_packages(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            build(root / "library", selected=["requirements-trace"])
            (root / "library/unrelated.txt").write_text("Excluded from the publication")
            manifest = seal(root / "library", root / "sealed")
            self.assertNotIn("library/unrelated.txt", manifest["files"])
            for relative, expected in manifest["files"].items():
                self.assertEqual(
                    digest((root / "sealed" / relative).read_bytes()), expected
                )
            self.assertEqual(verify(root / "sealed/library")["cases"], 2)

    def test_explicit_water_question_preserves_interval_outcome(self):
        from accept_studies import water

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            build(root / "library", selected=["water-study"], include_studies=True)
            result = water(root / "project", root / "library")
            self.assertEqual(result["waiting"]["status"], "waiting")
            self.assertEqual(
                result["answered"]["outputs"]["actual"]["conclusion"], "pass"
            )
            self.assertTrue(result["conditions"])
            self.assertEqual(result["answered"]["work"], [])


if __name__ == "__main__":
    unittest.main()
