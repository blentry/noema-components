"""Local offline audit regressions. No publication or solver runs."""

import base64
import hashlib
import sys
import unittest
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
        decision_record = {"review": review, "decision": decision, "reuse_candidates": candidates}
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
            "repeated_import": True,
            "cases": 3,
            "components": {"one": 1, "two": 2},
        }
        checks = {
            "status": "passed",
            "projects": 1,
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
            {"graphs": 7},
        ):
            with self.assertRaises(ValueError):
                replay.check_reports(
                    self.root, batches, checks, {**imports, "projects": [project | change]}
                )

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
            else:
                with self.assertRaises((ValueError, FileNotFoundError)):
                    replay.products(self.root, target, {"group": batch})

    def test_python_checksums_cannot_repeat(self):
        file = self.root / "uv.lock"
        file.write_bytes(b"pin")
        (self.root / "SHA256SUMS").write_text(f"{replay.checksum(file)}  uv.lock\n" * 2)
        with self.assertRaisesRegex(ValueError, "Invalid checksum entry"):
            offline_python.verify(self.root)

    def test_study_checks_real_plan_history(self):
        folder = self.root / "studies"
        studies = {
            "storage": (3, []),
            "reprice": (1, ["a", "b"]),
            "redispatch": (2, ["b"]),
            "instrument": (2, []),
            "detached": (1, ["model"]),
        }
        receipts = {}
        for name, (count, keys) in studies.items():
            root = folder / "natural" / name
            calls = [{"graph": str(i)} for i in range(count)]
            history = [{"execution": "previous", "key": k} for k in keys]
            receipts[name] = {
                "goal": name,
                "calls": calls,
                "count": count,
                "reused": history,
                "proposal": "p",
                "plan": "plan",
                "candidate": "c",
                "judgment": "j",
                "execution": "e",
            }
            bindings = [{"execution": "previous", "data_key": k} for k in keys]
            candidate = {"id": "c", "steps": [{"inputs": bindings}]}
            write(root / "draft.json", {"document": {"@id": name}, "missing_values": []})
            write(root / "proposal.json", {"proposal_graph": "p", "candidates": [candidate]})
            write(
                root / "plan.json",
                {
                    "goal": name,
                    "submitted_calls": calls,
                    "plan_graph": "plan",
                    "status": "ready",
                    "selected": "c",
                    "candidates": [candidate],
                },
            )
            write(
                root / "run.json",
                {
                    "plan": "plan",
                    "status": "completed",
                    "accepted": True,
                    "judgment": "j",
                    "execution": "e",
                },
            )
        write(
            folder / "natural.json",
            {"instrument": {"first": "pass", "detached": "unknown"}, "receipts": receipts},
        )
        self.assertEqual(replay.check_studies(self.root), 5)
        path = folder / "natural/reprice/plan.json"
        plan = replay.load(path)
        plan["candidates"][0]["steps"][0]["inputs"][0]["execution"] = "elsewhere"
        write(path, plan)
        with self.assertRaisesRegex(ValueError, "reprice"):
            replay.check_studies(self.root)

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


if __name__ == "__main__":
    unittest.main()
