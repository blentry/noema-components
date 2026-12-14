"""Local offline audit regressions. No publication or solver runs."""

import base64
import hashlib
import sys
import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import offline_python
import replay
import verify_publication as audit


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(audit.raw(data))


class OfflineTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def test_missing_pin_cannot_disable_checksum(self):
        write(self.root / "item", {})
        with self.assertRaisesRegex(ValueError, "digest"):
            audit.read(self.root, "item", None)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            audit.decode(b'{"key": 1, "key": 2}')

    def test_rules_are_read_in_core_order_without_running_them(self):
        source = self.root / "src/noema"
        lock = source / "datasets/ontology/lock.json"
        entry = {"graph": "urn:model", "file": "../semantic/pins", "sha256": ""}
        write(source / "datasets/semantic/pins", {"version": "1"})
        entry["sha256"] = replay.checksum(source / "datasets/semantic/pins")
        write(lock, {"noema_modules": [entry], "modules": []})
        code = (
            b"_ORACLE = b'fixture'\n"
            b"_RULE_FILES = ('verification.json', 'assessment.py')\n"
            b"raise RuntimeError('must not import core')\n"
        )
        (source / "assessment.py").write_bytes(code)
        write(source / "verification.json", {"rules": [2, 1]})
        oracle, modules, rules = audit.core_pins(self.root)
        self.assertEqual(oracle, "urn:noema:blob:" + audit.digest(b"fixture"))
        self.assertEqual(modules, {entry["graph"]: entry["sha256"]})
        self.assertEqual(rules, audit.digest(b'{"rules":[2,1]}' + code))
        write(source / "verification.json", {"rules": [1, 2]})
        self.assertNotEqual(audit.core_pins(self.root)[2], rules)
        write(source / "datasets/semantic/pins", {"version": "2"})
        with self.assertRaisesRegex(ValueError, "digest"):
            audit.core_pins(self.root)

    def test_core_installed_bytes_must_match_even_with_valid_receipt(self):
        path = self.root / "env/core/lib/python3.12/site-packages/noema/rules.py"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"fixed")
        wheel = {"inputs": {"src/noema/rules.py": replay.checksum(path)}}
        replay.check_install(self.root, wheel, wheel)
        path.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "rules.py"):
            replay.check_install(self.root, wheel, wheel)

    def test_case_digest_and_independent_reference(self):
        folder = self.root / "authoring/domain/fixture"
        folder.mkdir(parents=True)
        blob = folder / "source"
        blob.write_bytes(b"fixed")
        checksum = audit.digest(blob.read_bytes())
        spec = {
            "key": "entry",
            "group": "tools",
            "version": "2.1.0",
            "component": "urn:entry",
            "scope": "fixed",
            "sources": ["urn:manual"],
            "dependencies": {},
            "inputs": [
                {"name": "request", "concept": "urn:request"},
                {"name": "sample", "concept": "urn:sample"},
            ],
            "qualification": {"blobs": {"input": "source"}},
        }
        write(folder / "spec.json", spec)
        case = {
            "id": "one",
            "basis": "sum",
            "request": {"input": checksum},
            "inputs": {"sample": {"coordinate": 3}},
            "parameters": {"n": 1},
            "expected": {"answer": 2},
            "atol": 0.1,
        }
        write(folder / "cases.json", [case])
        fixture = {
            "id": "one",
            "basis": "sum",
            "atol": 0.1,
            "input": audit.digest(
                audit.raw({"input": {"@id": "urn:noema:blob:" + checksum}, "n": 1})
            ),
            "reference": audit.digest(audit.raw(case["expected"])),
            "inputs": {"sample": audit.digest(audit.raw(case["inputs"]["sample"]))},
        }
        frozen = {
            "entry": {
                "revision": "urn:entry:2.1.0",
                "scope": "fixed",
                "sources": ["urn:manual"],
                "draft": audit.digest(b"draft"),
                "case_source": audit.digest(audit.raw([case])),
                "cases": [fixture],
            }
        }
        self.assertEqual(audit.declarations(self.root, frozen)[0], {"entry": spec})
        for change in (
            {"revision": "urn:entry:2.1.1"},
            {"cases": []},
            {"cases": [fixture, fixture]},
            {"case_source": checksum},
            {"cases": [dict(fixture, reference=checksum)]},
            {"cases": [dict(fixture, inputs={})]},
            {"cases": [dict(fixture, inputs={"sample": checksum})]},
            {"cases": [dict(fixture, atol=0.2)]},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit.declarations(self.root, {"entry": frozen["entry"] | change})
        blob.write_bytes(b"different")
        with self.assertRaisesRegex(ValueError, "digest"):
            audit.declarations(self.root, frozen)

    def test_shared_schema_resolution_preserves_content_and_deduplicates_pins(self):
        schema = {"description": "Clocked reading", "type": "number"}
        data = audit.raw(schema)
        pin = "urn:noema:blob:" + audit.digest(data)
        port = {"name": "reading", "schema": {"$ref": pin}}
        spec = {"key": "x", "inputs": [dict(port)], "outputs": [dict(port)]}
        with self.assertRaisesRegex(ValueError, "schema"):
            audit.port_schemas(spec, {})
        self.assertEqual(audit.port_schemas(spec, {pin: data}), {pin})
        self.assertEqual(spec["inputs"][0]["schema"], schema)
        self.assertEqual(spec["outputs"][0]["schema"], schema)
        self.assertFalse(audit.port_schemas(spec, {}))
        spec["inputs"][0]["schema"]["description"] = " "
        with self.assertRaisesRegex(ValueError, "description"):
            audit.port_schemas(spec, {})

    def test_admission_binds_graph_candidates_and_author(self):
        decision = {
            "author": "urn:author",
            "choice": "refine",
            "boundary": "local",
            "reason": "test",
            "evidence_limits": "fixed",
        }
        compared = [{"component": "urn:previous", "graph": "urn:previous:1"}]
        spec = {"decision": decision, "compared": compared}
        row = {"graph": "urn:entry:3", "digest": audit.digest(b"declaration")}
        candidates = [dict(compared[0], reason="scope")]
        review = audit.index_digest({**row, "reuse_candidates": candidates})
        decision_record = {
            "review": review,
            "decision": decision,
            "reuse_candidates": candidates,
        }
        decision_record["digest"] = audit.index_digest({**row, **decision_record})
        row["admission"] = decision_record
        audit.admission(row, spec)
        for changed in (
            {"graph": "urn:other"},
            {"digest": audit.digest(b"replacement")},
            {"admission": None},
            {"admission": dict(decision_record, review="stale")},
            {"admission": dict(decision_record, reuse_candidates=[])},
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                audit.admission(row | changed, spec)
        for changed in ({"decision": dict(decision, choice="replace")}, {"compared": []}):
            with self.assertRaises(ValueError):
                audit.admission(row, spec | changed)

    def test_upgrade_preserves_identity_but_reports_new_materials(self):
        fixed = {"id": "initial", "input": "a", "reference": "b"}
        previous = {"test": {"revision": "urn:fixture:5.0.0", "cases": [fixed]}}
        current = {
            "test": {
                "revision": "urn:fixture:6.0.0",
                "cases": [dict(fixed, input="d"), dict(fixed, id="extra")],
            }
        }
        expected = {"test": "urn:fixture:6.0.0"}
        result = replay.continuity(previous, current, expected)
        self.assertEqual(result, {"revisions": 1, "cases": 1, "changed": ["test/initial"]})
        for row in (
            {"revision": "urn:other:6.0.0"},
            {"revision": "urn:fixture:5.0.0"},
            {"cases": [dict(fixed, id="other")]},
        ):
            with self.assertRaisesRegex(ValueError, "test"):
                replay.continuity(previous, {"test": current["test"] | row}, expected)

    @patch.object(replay, "REVISIONS", {"motion-verify": "urn:noema:component:motion-verify:6.0.1"})
    def test_patch_only_changes_the_named_graph_and_keeps_qualification_inputs(self):
        key = "motion-verify"
        old = "urn:noema:component:motion-verify:6.0.0"
        new = "urn:noema:component:motion-verify:6.0.1"
        case = {"id": "fixed", "input": "x", "reference": "y", "atol": 0.1}
        base = {
            "revision": "urn:other:6.0.0",
            "draft": "a",
            "cases": [case],
            "case_source": "fixed",
        }
        previous = {"other": base, key: dict(base, revision=old)}
        changed = dict(base, revision=new, draft="b")
        current = {"other": base, key: changed}
        same = {"graph": base["revision"], "admission": "first", "materials": ["source"]}
        original = {"revisions": [same, {"graph": old}]}
        index = {"revisions": [{"graph": new}, same]}

        def check(frozen=current, manifest=index):
            return replay.check_revision(previous, frozen, original, manifest)

        self.assertEqual(check(), {"revisions": 2, "cases": 2, "changed": []})
        for frozen in (
            previous,
            {key: changed},
            dict(current, other=dict(base, draft="b")),
            dict(current, other=dict(base, revision="urn:other:6.0.1")),
            current | {key: dict(changed, revision="urn:other:6.0.1")},
            current | {key: dict(changed, cases=[dict(case, reference="z")])},
            current | {key: dict(changed, case_source="changed")},
        ):
            with self.subTest(frozen=frozen), self.assertRaises(ValueError):
                check(frozen)
        for rows in (
            original["revisions"],
            [*index["revisions"], {"graph": old}],
            [{"graph": new}, dict(same, admission="changed")],
            [{"graph": new}, dict(same, materials=[])],
        ):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                check(manifest={"revisions": rows})

    @patch.object(replay, "REVISIONS", {"motion-verify": "urn:noema:component:motion-verify:6.0.1"})
    def test_author_must_compare_the_replaced_revision_as_well_as_the_original_batch(self):
        key = "motion-verify"
        original = {"other": {"revision": "urn:old:5"}}
        previous = {"other": {"revision": "urn:old:6"}, key: {"revision": "urn:verify:6"}}
        specs = {
            name: {
                "component": owner,
                "decision": {"choice": "revise"},
                "compared": [{"component": owner, "graph": old[name]["revision"]}],
            }
            for name, owner, old in ((key, "urn:verify", previous), ("other", "urn:old", original))
        }
        replay.review_revisions(specs, original, previous)
        with self.assertRaisesRegex(ValueError, key):
            replay.review_revisions(specs, {**original, key: {"revision": "urn:verify:5"}}, previous)
        for name, spec in specs.items():
            for change in ({"compared": []}, {"decision": {"choice": "create"}}):
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                    replay.review_revisions(specs | {name: spec | change}, original, previous)

    def test_bench_agreement_checks_all_samples_and_types(self):
        fixed = {"command": [1.0, -1.0], "settling_s": None, "passed": False}
        self.assertTrue(replay.same_samples(dict(fixed, command=[1.0 + 1e-9, -1.0]), fixed))
        for change in (
            {"command": [True, -1.0]},
            {"command": [1.0]},
            {"command": [1.0, 1.0]},
            {"command": [1.0, float("nan")]},
            {"settling_s": 0.0},
            {"passed": 0},
            {"extra": []},
        ):
            with self.subTest(change=change):
                self.assertFalse(replay.same_samples(fixed | change, fixed))

    def test_program_delivery_must_match_the_frozen_graph_and_every_resource(self):
        library = self.root / "library"
        folder = self.root / "bench"
        name = "motion-verify"
        source = library / "authoring/motion" / name
        graph = replay.REVISIONS[name]
        offer = {
            "entry": "run.py",
            "function": "bench",
            "environment": {"python": "3"},
            "license": "LICENSE",
            "files": ["run.py", "check.py", "LICENSE"],
        }
        spec = {"component": "urn:test", "delivery": {"bench": offer}}
        write(source / "spec.json", spec)
        write(library / "library.json", {"revisions": [{"graph": graph, "digest": "graph"}]})
        files = {}
        for file in offer["files"]:
            write(source / file, file)
            write(folder / name / file, file)
            files[name + "/" + file] = audit.digest(audit.raw(file))
        manifest = {
            "graph": graph,
            "graph_digest": "graph",
            "component": "urn:test",
            "component_graph": graph,
            "owner": "urn:test",
            "implementation": graph + "/delivery/bench",
            "entry": name + "/run.py",
            "function": "bench",
            "environment": offer["environment"],
            "license": name + "/LICENSE",
            "files": files,
            "resources": files,
            "materials": [],
            "dependencies": [],
        }
        path = folder / "manifest.json"
        write(path, manifest)
        self.assertEqual(replay.check_bench(library, self.root, graph), files[name + "/check.py"])
        for change in ({"graph_digest": "old"}, {"function": "run"}, {"files": {}}):
            write(path, manifest | change)
            with self.assertRaisesRegex(ValueError, "delivery"):
                replay.check_bench(library, self.root, graph)
        write(path, manifest)
        write(folder / name / "check.py", "changed")
        with self.assertRaisesRegex(ValueError, "delivery"):
            replay.check_bench(library, self.root, graph)

    def test_receipt_covers_all_upstream_files(self):
        dependency = SimpleNamespace(path="upstream", materials={"a": "pinned"})
        subject = SimpleNamespace(
            name="release",
            path="graph",
            digest="digest",
            materials={},
            scope={"asset", "release"},
            admission={"review": "review", "digest": "record", "reuse_candidates": []},
        )
        releases = {"asset": dependency, "release": subject}
        entry = {
            "graph": "release",
            "digest": "digest",
            "review": "review",
            "compared": [],
            "admission_digest": "record",
            "files": ["graph", "library.json", "pinned", "upstream"],
        }
        audit.publication_receipt(entry, subject, releases)
        for files in (
            ["library.json"],
            [*entry["files"], "extra"],
            [*entry["files"], "pinned"],
        ):
            with self.assertRaisesRegex(ValueError, "receipt"):
                audit.publication_receipt(dict(entry, files=files), subject, releases)

    def test_projection_uses_exact_declared_path(self):
        data = audit.raw({"value": {"a/b": [{"~": 0}, {"~": False}]}})
        self.assertEqual(audit.projected(data, "/value/a~1b/0/~0"), b"0")
        self.assertEqual(audit.projected(data, "/value/a~1b/1/~0"), b"false")
        for pointer in ("/value/a~1b/01", "/value/a~1b/2", "/value/a~2b", "/other", "value"):
            with self.assertRaises(ValueError):
                audit.projected(data, pointer)

    def test_material_closure_per_group(self):
        specs = {
            "root": {"dependencies": {"asset": "urn:asset"}},
            "asset": {"dependencies": {"tool": "urn:tool"}},
            "tool": {"dependencies": {}},
        }
        frozen = {k: {"revision": "urn:" + k, "cases": [{"id": k}]} for k in specs}
        scopes = audit.scopes(specs, frozen)
        releases = {"urn:" + k: SimpleNamespace(group=k, scope=scopes[k]) for k in specs}
        batches = audit.schedule(releases, frozen)
        self.assertEqual(set(batches["root"]), set(specs))
        self.assertEqual(set(batches["asset"]), {"asset", "tool"})
        self.assertEqual(batches["tool"], {"tool": ["tool"]})
        projects = [self.root / group for group in batches]
        with self.assertRaisesRegex(ValueError, "groups"):
            audit.assignments(projects[:-1], releases, frozen)
        project = projects[0]
        partial = {"root": frozen["root"]}
        write(project / "freeze.json", partial)
        for paths in (projects, [project]):
            assigned = audit.assignments(paths, releases, frozen)
            with self.assertRaisesRegex(ValueError, "incomplete"):
                audit.project_audit(project, releases, assigned[project], {}, None)
        for dep in ({"asset": "urn:wrong"}, {"missing": "urn:missing"}, {"root": "urn:root"}):
            specs["tool"]["dependencies"] = dep
            with self.assertRaises(ValueError):
                audit.scopes(specs, frozen)

    def test_import_must_match_each_group_even_with_right_total(self):
        batches = {"group": {"one": ["a"], "two": ["b", "c"]}}
        export = {"graphs": 8, "blobs": 4}
        write(self.root / "results/group/export.json", export)
        project = {
            **export,
            "project": "/runtime/results/group",
            "workspace": "/runtime/imports/group-1234",
            "repeated_import": True,
            "cases": 3,
            "components": {"one": 1, "two": 2},
        }
        checks = {
            "status": "passed",
            "projects": 1,
            "graphs": 8,
            "objects": 4,
            "unique_cases": 3,
            "revisions": 2,
            "receipts": 3,
            "claim_results": 6,
        }
        imports = {"status": "passed", "cases": 3, "projects": [project]}
        replay.check_reports(self.root, batches, checks, imports)
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            replay.check_reports(self.root, batches, checks | {"claim_results": 5}, imports)
        for change in (
            {"components": {"one": 2, "two": 1}},
            {"repeated_import": False},
            {"workspace": "/runtime/results/group"},
            {"graphs": 7},
        ):
            with self.assertRaises(ValueError):
                replay.check_reports(
                    self.root, batches, checks, {**imports, "projects": [project | change]}
                )

    def test_method_and_component_logs_must_cover_distinct_test_suites(self):
        path = self.root / "library/authoring/domain/entry"
        write(path / "spec.json", {"key": "entry"})
        (path / "test_driver.py").touch()
        (self.root / "regressions").mkdir()
        log = self.root / "regressions/entry-test_driver.log"
        log.write_text("test_run (test_driver.T.test_run) ... ok\nRan 1 test in 0s\nOK\n")
        methods = self.root / "methods.log"
        self.assertIn("tests.evidence.test_proposition_support", replay.METHOD_SUITES)
        self.assertIn("tests.execution.test_research_history", replay.METHOD_SUITES)
        text = "".join(f"test_check ({s}.T.test_check) ... ok\n" for s in replay.METHOD_SUITES)
        text += f"Ran {len(replay.METHOD_SUITES)} tests in 0s\nOK\n"
        methods.write_text(text)
        self.assertEqual(replay.check_tests(self.root, self.root)["component_tests"], 1)
        for changed in (
            text.replace(replay.METHOD_SUITES[0], replay.METHOD_SUITES[1]),
            text.replace("... ok", "... skipped", 1),
        ):
            methods.write_text(changed)
            with self.assertRaisesRegex(ValueError, "Incomplete"):
                replay.check_tests(self.root, self.root)
        log.unlink()
        with self.assertRaisesRegex(ValueError, "regression"):
            replay.check_tests(self.root, self.root)

    def test_case_step_rejects_a_repeated_receipt(self):
        batches = {"group": {"item": ["a", "b"]}}
        project = self.root / "results/group"
        frozen = {"item": {"cases": [{"id": "b"}, {"id": "a"}]}}
        write(self.root / "freeze.json", frozen)
        write(project / "freeze.json", frozen)
        write(project / "receipts/item.json", frozen["item"])
        replay.check_results(self.root, self.root, batches)
        write(project / "receipts/item.json", {"cases": [{"id": "a"}, {"id": "a"}]})
        with self.assertRaisesRegex(ValueError, "Wrong cases"):
            replay.check_results(self.root, self.root, batches)

    def test_product_inventory_includes_every_wheel_and_every_case(self):
        folder = self.root / "library/authoring/domain/wheels"
        wheels = ["first.whl", "second.whl"]
        write(
            folder / "spec.json",
            {"key": "roman-wheel", "resources": {name: ["run"] for name in wheels}},
        )
        for name in wheels:
            (folder / name).write_bytes(name.encode())
        app = folder.parent / "application"
        write(app / "spec.json", {"key": "python-offline-product"})
        write(app / "cases.json", [{"id": "test", "request": {"filename": "demo.pyz"}}])
        batch = {key: wheels if key == "roman-wheel" else ["test"] for key in replay.FORMATS}
        for attempt in ("complete", "replace", "omit", "wrong-app"):
            target = self.root / attempt
            for key, cases in batch.items():
                field, sha, product = replay.FORMATS[key]
                for case in cases:
                    if attempt == "omit" and case == wheels[-1]:
                        continue
                    name = product or (wheels[0] if attempt == "replace" else case)
                    prefix = ""
                    if key == "python-offline-product":
                        name = "renamed.pyz" if attempt == "wrong-app" else "demo.pyz"
                        prefix = "sha256:"
                    data = name.encode()
                    report = {
                        field: base64.b64encode(data).decode(),
                        "filename": name,
                        sha: prefix + hashlib.sha256(data).hexdigest(),
                    }
                    write(
                        target / "results/group/artifacts" / key / (case + ".json"),
                        {"value": report},
                    )
            if attempt == "complete":
                replay.products(self.root, target, {"group": batch})
                self.assertTrue(set(wheels) <= replay.load(target / "products/sha256.json").keys())
                replay.products(self.root, target, {"group": batch}, verify=True)
                (target / "products" / wheels[0]).write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "product"):
                    replay.products(self.root, target, {"group": batch}, verify=True)
                self.assertEqual((target / "products" / wheels[0]).read_bytes(), b"changed")
            else:
                with self.assertRaises((ValueError, FileNotFoundError)):
                    replay.products(self.root, target, {"group": batch})

    def test_python_checksums_cannot_repeat(self):
        file = self.root / "uv.lock"
        file.write_bytes(b"pin")
        (self.root / "SHA256SUMS").write_text(f"{replay.checksum(file)}  uv.lock\n" * 2)
        with self.assertRaisesRegex(ValueError, "Invalid checksum entry"):
            offline_python.verify(self.root)

    def test_ordered_rounds_require_exactly_the_declared_work(self):
        summary = {
            "proposals": ["p", "q"],
            "plans": ["a", "b"],
            "executions": ["x", "y"],
        }
        rounds = [
            {
                "draft": {"document": {"@id": goal}},
                "proposal": {"proposal_graph": proposal, "goal": goal},
                "plan": {"plan_graph": plan, "goal": goal},
                "run": {"execution": execution, "plan": plan},
            }
            for goal, proposal, plan, execution in [("g", "p", "a", "x"), ("h", "q", "b", "y")]
        ]
        records = {"request": {}, "draft": rounds[0]["draft"], "rounds": rounds}
        self.assertEqual(audit.checked_rounds(summary, records), rounds)
        for field, changed in (
            ("proposals", ["q", "p"]),
            ("plans", ["a", "a"]),
            ("executions", ["x"]),
            ("executions", ["x", "y", "extra"]),
        ):
            with self.subTest(field=field, changed=changed), self.assertRaises(ValueError):
                audit.checked_rounds(summary | {field: changed}, records)
        rounds[1]["run"]["plan"] = "a"
        with self.assertRaises(ValueError):
            audit.checked_rounds(summary, records)

    def test_study_checks_real_plan_history(self):
        root = self.root / "reprice"
        goal = "urn:noema:goal:" + replay.context_digest("r/run/0")
        parent = "urn:noema:goal:" + replay.context_digest("first/run/0")
        history = {"execution": "previous", "key": "a", "concept": "meter"}
        calls = [{"graph": "g", "component": "urn:read"}]
        receipt = {
            "receipt": "r",
            "goal": goal,
            "calls": calls,
            "count": 1,
            "steps": 4,
            "reused": [history],
            "proposal": "p",
            "plan": "plan",
            "candidate": "c",
            "judgment": "j",
            "execution": "r/run/0",
        }
        bindings = [{"execution": "previous", "data_key": "a", "automatic": True}]
        candidate = {"id": "c", "calls": calls, "steps": [{"inputs": bindings}], "outputs": []}
        write(
            root / "request.json",
            {"request": "reprice", "base": "first", "change": {"price": 5}},
        )
        draft = {
            "@id": goal,
            "@graph": [{"@type": "Goal", "revises": {"@id": parent}}],
        }
        write(root / "draft.json", {"document": draft, "missing_values": []})
        write(
            root / "proposal.json",
            {
                "proposal_graph": "p",
                "candidates": [candidate],
                "status": "proposed",
                "goal": goal,
                "semantic_check": {"status": "consistent"},
            },
        )
        plan = {
            "goal": goal,
            "semantic_check": {"status": "consistent"},
            "submitted_calls": calls,
            "plan_graph": "plan",
            "status": "ready",
            "selected": "c",
            "candidates": [candidate],
        }
        write(root / "plan.json", plan)
        nodes = [
            {"@id": "plan", audit.N + "stageInput": [{"@id": "in"}]},
            {
                "@id": "in",
                audit.N + "fromKey": [{"@id": "a"}],
                audit.N + "fromExecution": [{"@id": "previous"}],
                audit.N + "actualConcept": [{"@id": "meter"}],
            },
        ]
        write(root / "plan-graph.json", [{"@id": "plan", "@graph": nodes}])
        run = {
            "status": "completed",
            "plan": "plan",
            "judgment": "j",
            "execution": "r/run/0",
            "steps": 4,
            "data": {},
            "accepted": True,
            "claim_results": [{"verdict": "pass", "evidence": ["check"]}],
        }
        write(root / "run.json", run)
        work = {
            key: replay.load(root / (key + ".json")) for key in ("draft", "proposal", "plan", "run")
        }
        records = {
            "request": replay.load(root / "request.json"),
            "draft": work["draft"],
            "rounds": [work],
        }
        write(root / "records.json", records)
        summary = {k: receipt[k] for k in ("receipt", "goal", "judgment", "reused")}
        summary.update(
            proposals=["p"],
            plans=["plan"],
            executions=["r/run/0"],
            status="completed",
            base="first",
            work=calls,
            outputs={},
            claim_results=run["claim_results"],
            questions=[],
            activities=[],
            decisions=[],
            accepted=True,
        )
        write(root / "advance.json", summary)
        self.assertEqual(replay.check_trial(root, receipt)[0], run)
        for key, change in (
            ("proposal", {"unverified": ["gap"]}),
            ("proposal", {"semantic_check": {"status": "unknown"}}),
            ("plan", {"semantic_check": {"status": "inconsistent"}}),
            ("request", {"candidate": calls}),
            ("request", {"available": [{"execution": "previous", "key": "a"}]}),
        ):
            before = records[key] if key == "request" else work[key]
            edited = {key: before | change}
            write(root / (key + ".json"), edited[key])
            write(
                root / "records.json",
                records | (edited if key == "request" else {"rounds": [work | edited]}),
            )
            with self.subTest(key=key, change=change), self.assertRaises(ValueError):
                replay.check_trial(root, receipt)
            write(root / (key + ".json"), before)
        write(root / "records.json", records)
        write(root / "advance.json", dict(summary, claim_results=[]))
        with self.assertRaises(ValueError):
            replay.check_trial(root, receipt)
        write(root / "advance.json", summary)
        bindings[0]["execution"] = "elsewhere"
        write(root / "plan.json", plan)
        write(root / "records.json", records | {"rounds": [work | {"plan": plan}]})
        with self.assertRaisesRegex(ValueError, "reprice"):
            replay.check_trial(root, receipt)
        history["execution"] = "elsewhere"
        with self.assertRaisesRegex(ValueError, "reprice"):
            replay.check_trial(root, receipt)

    def test_recomputation_checks_values_types_and_source(self):
        concept = "urn:noema:concept:StorageGridCostComparison"
        bill = {"request": {}, "inputs": {}, "value": {"cost": 1}}
        receipt = {"execution": "cold", "bill": audit.digest(audit.raw(bill))}
        revised = {"execution": "new", "data": {concept: bill}}
        cold = dict(revised, execution="cold")
        replay.check_recalculation("price", receipt, revised, cold)
        for altered in (revised, dict(cold, data={concept: dict(bill, value={"cost": True})})):
            with self.assertRaisesRegex(ValueError, "price"):
                replay.check_recalculation("price", receipt, revised, altered)

    def test_decision_is_bound_to_checked_output_arguments_and_contracts(self):
        question = {"relation": "urn:low", "scope": "urn:probe", "arguments": {"x": "meter"}}
        request = {"goal": "urn:check", "decide": [question], "adopt": ["urn:g"]}
        output = {"value": {"verdict": "fail"}}
        digest = replay.artifact(output)
        source = {
            "component": "urn:c",
            "graph": "urn:g",
            "output": "report",
            "pointer": "/value",
            "argument_pointers": {"x": "/point"},
        }
        measurement = {"point": 7, "certificate": "independent"}
        entry = {"question": question, "contracts": {"x": "pin"}, "sources": [source]}
        plan = {"decisions": [entry]}
        proof = {
            **source,
            "conditions": [],
            "execution": "run",
            "event": "call",
            "basis": None,
            "artifact": digest,
            "materials": {"x": replay.artifact(measurement)},
            "checks": ["event"],
            "verdict": "fail",
        }
        identity = {
            **question,
            "contracts": {"x": "pin"},
            "arguments": {"x": hashlib.sha256(b"7").hexdigest()},
        }
        iri = "urn:noema:proposition:" + hashlib.sha256(audit.raw(identity)).hexdigest()
        claim = {
            "invocation": "call",
            "component_graph": "urn:g",
            "component": "urn:c",
            "bindings": [{"artifact": digest}],
            "evidence": ["event"],
            "verdict": "pass",
        }
        answer = {
            **question,
            "proposition": iri,
            "identity": identity,
            "conflicts": [],
            "evidence": [proof],
            "verdict": "fail",
        }
        run = {
            "execution": "run",
            "data": {"meter": measurement, "report": output},
            "decisions": [answer],
            "claim_results": [claim],
        }
        replay.check_decisions(request, run, plan)
        for item, key, bad in (
            (proof, "checks", ["other"]),
            (entry, "contracts", {"x": "changed"}),
            (run["data"], "meter", dict(measurement, certificate="forged")),
            (identity, "arguments", {"x": "wrong"}),
            (proof, "argument_pointers", {"x": ""}),
            (proof, "materials", {"x": replay.artifact(7)}),
            (proof, "artifact", replay.artifact(6)),
            (claim, "verdict", "fail"),
            (answer, "verdict", "pass"),
        ):
            original, item[key] = item[key], bad
            with self.assertRaisesRegex(ValueError, "decision"):
                replay.check_decisions(request, run, plan)
            item[key] = original

    def test_all_local_drafts_have_declared_scopes(self):
        # Exercise author-side data construction only, without an MCP server.
        from pyoxigraph import Dataset, RdfFormat, parse, serialize

        sys.path.insert(0, str(Path(__file__).resolve().parent / "campaign"))
        try:
            from catalog import load
            from declaration import Revision
        finally:
            sys.path.pop(0)

        studies = load()
        specs = {k: s.spec for k, s in studies.items()}
        folders = {k: s.directory for k, s in studies.items()}
        frozen = {k: {"revision": s.graph} for k, s in studies.items()}
        scopes = audit.scopes(specs, frozen)
        for key, study in studies.items():
            revision = Revision(study, studies, self.root / key)
            document = audit.raw(revision.document())
            data = serialize(
                Dataset(parse(document, format=RdfFormat.JSON_LD)), format=RdfFormat.JSON_LD
            )
            graph = audit.Graph(data, {"graph": study.graph, "digest": audit.rdf_digest(document)})
            graph.materials = revision.files
            cases = [
                {
                    **{k: v for k, v in case.items() if k != "inputs"},
                    "input": audit.digest(audit.raw(study.request(case))),
                    "inputs": {
                        k: audit.digest(audit.raw(v)) for k, v in case.get("inputs", {}).items()
                    },
                    "reference": audit.digest(audit.raw(case["expected"])),
                }
                for case in study.cases
            ]
            audit.check_declaration(graph, folders, specs, key, {"cases": cases})
            self.assertEqual(set(audit.blob_refs(graph.nodes)), revision.files.keys())
            self.assertEqual(scopes[key], {s.graph for s in load([key]).values()})
            self.assertEqual(revision.pins, set(study.spec["dependencies"].values()))
            if key == "engineering-study":
                delegated = next(
                    n for n in graph.typed("Invoke") if graph.values(n, "delegatedSource")
                )
                check = graph.one(study.component, "requiresCheck")
                for node, prop, replacement in (
                    (study.component, "effect", [{"@value": "pure"}]),
                    (study.graph + "/in/request", "schema", []),
                    (delegated, "delegatedSource", [{"@id": "urn:another"}]),
                    (delegated, "effect", [{"@value": "external"}]),
                    (check, "effect", []),
                ):
                    properties = graph.nodes[node]
                    prior, properties[audit.N + prop] = properties[audit.N + prop], replacement
                    with self.subTest(node=node, prop=prop), self.assertRaises(ValueError):
                        audit.check_declaration(graph, folders, specs, key, {"cases": cases})
                    properties[audit.N + prop] = prior


if __name__ == "__main__":
    unittest.main()
