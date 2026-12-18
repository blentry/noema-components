"""Small current-API lifecycle, sample and caller contract checks."""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from build_library import ROOT, build
from core_lifecycle import COMPUTE, DirectBaseline, audit, changed_fields, fixture
from noema import api, components
from noema.model import canonical, digest
from qualify_library import qualify
from verify_publication import verify


class BaselineTests(unittest.TestCase):
    def test_same_code_cache_invalidation_reopen_and_empty_receiver_cache(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            direct = DirectBaseline(directory / "source")
            inputs = {"energy_j": 120, "capacity_j_per_k": 30}
            first = direct.execute(inputs, checked=False)
            inputs["ceiling_k"] = 5
            checked = direct.execute(inputs, checked=True)
            inputs["ceiling_k"] = 3
            limit = direct.execute(inputs, checked=True)
            inputs["energy_j"] = 60
            changed = direct.execute(inputs, checked=True)
            method = direct.execute(inputs, checked=True, method="alternate")
            reopened = DirectBaseline(directory / "source").execute(inputs, checked=True, method="alternate")
            moved = DirectBaseline(directory / "target").execute(inputs, checked=True, method="alternate")
            self.assertEqual([row["new_calls"] for row in (first, checked, limit, changed, method, reopened, moved)],
                             [1, 1, 1, 2, 2, 0, 2])
            self.assertEqual([row["accepted"] for row in (first, checked, limit, changed, method)],
                             [None, True, False, True, True])
            self.assertEqual(reopened["reused_calls"], 2)
            self.assertEqual(moved["reused_calls"], 0)

    def test_fixture_is_local_explicit_and_changes_are_measured(self):
        definition, append = fixture()
        self.assertEqual(len(definition["process"]), 1)
        self.assertEqual(definition["claims"], [])
        self.assertEqual(append["inputs"]["ceiling_k"]["semantics"]["unitCode"], "K")
        changed = deepcopy(definition)
        changed["process"][0]["driver"]["function"] = "alternate"
        self.assertEqual(changed_fields(definition, changed), ["/process/0/driver/function"])

    def test_baseline_preserves_explicit_source_identity(self):
        with tempfile.TemporaryDirectory() as temporary:
            direct = DirectBaseline(Path(temporary))
            values = {"energy_j": 120, "capacity_j_per_k": 30}
            first = direct.call(COMPUTE, "rise", values, {"energy_j": {"source": "meter-A"}})
            second = direct.call(COMPUTE, "rise", values, {"energy_j": {"source": "meter-B"}})
            repeated = direct.call(COMPUTE, "rise", values, {"energy_j": {"source": "meter-A"}})
            self.assertEqual(first[0], second[0])
            self.assertNotEqual(first[1], second[1])
            self.assertFalse(second[2])
            self.assertTrue(repeated[2])


class CallerTests(unittest.TestCase):
    def test_both_library_tools_read_every_page(self):
        entries = [{"id": f"urn:test:component:{index}", "revision": digest(index)} for index in range(3)]
        pages = [{"items": entries[:2], "offset": 0, "limit": 100, "total": 3, "next_offset": 2},
                 {"items": entries[2:], "offset": 2, "limit": 100, "total": 3, "next_offset": None}]

        def resolve(reference, libraries):
            return SimpleNamespace(**reference, assets={}, definition={"cases": [], "metadata": {"key": reference["id"]}})

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            library = root / "library"
            library.mkdir()
            (library / "library.json").write_bytes(canonical({"format": "noema.library/1", "components": []}))
            with patch("qualify_library.components.discover", side_effect=pages) as discovery, \
                    patch("qualify_library.components.resolve", side_effect=resolve), \
                    patch("qualify_library.api.open_project"), \
                    patch("qualify_library.api.operate", return_value={"cases": [], "passed": True}):
                result = qualify(root / "project", library)
                self.assertTrue(result["passed"])
                self.assertEqual(result["revisions"], 3)
                self.assertEqual([call.kwargs["offset"] for call in discovery.call_args_list], [0, 2])
            with patch("verify_publication.components.discover", side_effect=pages) as discovery, \
                    patch("verify_publication.components.resolve", side_effect=resolve), \
                    patch("verify_publication.compile_component", return_value=SimpleNamespace(fingerprint="pin")):
                result = verify(library)
                self.assertEqual(result["revisions"], 3)
                self.assertEqual([call.kwargs["offset"] for call in discovery.call_args_list], [0, 2])

    def test_acceptance_helper_requests_full_results(self):
        from accept_studies import run

        with tempfile.TemporaryDirectory() as temporary, patch("accept_studies.api.advance") as advance:
            root = Path(temporary)
            run(root / "project", root / "library", "urn:test:study", "request", {})
            self.assertIs(advance.call_args.kwargs["detail"], True)


class StudyTests(unittest.TestCase):
    def test_motion_evaluation_and_compliance_have_distinct_checked_expectations(self):
        path = ROOT / "authoring/studies/motion-control/options.py"
        spec = importlib.util.spec_from_file_location("motion_options", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for verdict, evaluate, compliant in (("pass", True, True), ("fail", True, False), ("unknown", False, False)):
            report = {"value": {"decision": {"verdict": verdict}}}
            self.assertIs(module.check_goal({"goal": "evaluate", "verification": report}, {}), evaluate)
            self.assertIs(module.check_goal({"goal": "obtain_compliant", "verification": report}, {}), compliant)

    def test_three_samples_preserve_case_bytes_and_declare_aliases(self):
        for name in ("motion-control", "storage-comparison", "water-study"):
            path = ROOT / "authoring/studies" / name / "component.json"
            component = components.load(path)
            self.assertTrue(component.definition["metadata"]["aliases"])
            self.assertEqual(component.definition["cases"], [])
        motion = components.load(ROOT / "authoring/studies/motion-control/component.json").definition
        self.assertTrue(motion["claims"])
        self.assertEqual(motion["claims"][0]["expected"], "pass")
        for name in ("device", "linear", "rotary", "transmission"):
            self.assertNotIn("default", motion["inputs"][name])
        self.assertIn("default", motion["inputs"]["controller"])
        self.assertIsNone(motion["inputs"]["controller"]["default"])

    def test_partial_motion_asks_only_for_the_selected_device(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            build(root / "library", selected=["motion-control"], include_studies=True)
            project = root / "project"
            project.mkdir()
            first = api.advance(str(project), request="partial", component="urn:noema:study:motion-control",
                                inputs={"goal": "evaluate"}, libraries=[str(root / "library")], detail=True)
            self.assertEqual(first["status"], "waiting", first)
            self.assertEqual(first["work"], [])
            question, = first["questions"]
            selected = api.advance(str(project), request="rotary", action="resume", run=first["run"],
                                  answers=[{"question": question["id"], "value": "rotary",
                                            "source": "urn:test:engineer", "basis": "Select the rotary device", "conditions": []}],
                                  detail=True)
            self.assertEqual(selected["status"], "waiting", selected)
            self.assertEqual(selected["work"], [])
            question, = selected["questions"]
            self.assertEqual(question["detail"]["contract"]["concept"], "urn:noema:concept:RigidRotaryStage")
            self.assertNotIn("linear", question["detail"].get("context", {}))
            self.assertNotIn("transmission", question["detail"].get("context", {}))

    def test_motion_preview_is_read_only_and_null_is_an_actual_supplied_value(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            build(root / "library", selected=["motion-control"], include_studies=True)
            project = root / "project"
            project.mkdir()
            preview = api.advance(str(project), request="preview", component="urn:noema:study:motion-control",
                                  inputs={"device": "rotary", "goal": "evaluate"}, libraries=[str(root / "library")],
                                  mode="preview", detail=True)
            self.assertFalse(preview["executed"])
            unresolved = [row for row in preview["unresolved"] if row.get("kind") == "input"]
            self.assertTrue(any(row.get("name") == "rotary" or row.get("step", "").endswith("/rotary")
                                for row in unresolved), preview)
            self.assertFalse(any(row.get("name") in {"linear", "transmission"} for row in unresolved), preview)
            self.assertEqual(api.open_project(str(project))["recent"], [])
            failed = api.advance(str(project), request="explicit-null", component="urn:noema:study:motion-control",
                                 inputs={"device": "rotary", "rotary": None, "goal": "evaluate"},
                                 libraries=[str(root / "library")], detail=True)
            self.assertEqual(failed["status"], "failed", failed)
            self.assertEqual(failed["work"], [])
            self.assertNotIn("questions", failed.get("outputs", {}))

    def test_water_keeps_conditions_without_recomputing_the_certificate(self):
        from accept_studies import water

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            build(root / "library", selected=["water-study"], include_studies=True)
            result = water(root / "project", root / "library")
            self.assertEqual(result["answered"]["outputs"]["actual"]["conclusion"], "pass")
            self.assertTrue(result["conditions"])
            self.assertEqual(result["answered"]["work"], [])


class LifecycleTests(unittest.TestCase):
    def test_real_public_lifecycle_and_same_source_direct_baseline(self):
        with tempfile.TemporaryDirectory() as temporary:
            report = audit(Path(temporary) / "audit")
            self.assertTrue(report["passed"])
            self.assertEqual(report["model_calls"], 0)
            self.assertEqual([row["outputs"]["rise_k"] for row in report["stages"]], [4, 4, 4, 2, 2, 2, 3])
            self.assertEqual([row["accepted"] for row in report["stages"]], [None, True, False, True, True, True, False])
            self.assertTrue(all(row["integrity"]["ok"] for row in report["stages"]))
            self.assertFalse(report["transfer"]["active_evidence"])
            self.assertIsNone(report["costs"]["human_authoring_seconds"])
            self.assertGreater(report["costs"]["external_wrapper_functions"], 0)
            self.assertEqual(report["old_records"][0]["then_accepted"], None)
            self.assertEqual(report["extraction"]["open_inputs"], ["energy_j", "capacity_j_per_k", "ceiling_k"])


if __name__ == "__main__":
    unittest.main()
