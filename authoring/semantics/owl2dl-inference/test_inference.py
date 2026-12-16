"""Local checks plus real current-API qualification, requiring the semantic runtime."""

import json
import shutil
import sys
import unittest
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from check import check
from reasoning import evaluate

ROOT = Path(__file__).parent
DEFINITION = json.loads((ROOT / "component.json").read_text())
MATERIALS = {
    "sha256:" + sha256((ROOT / path).read_bytes()).hexdigest(): (
        ROOT / path
    ).read_bytes()
    for path in DEFINITION["materials"].values()
}
JAVA = shutil.which("java")


def resolved(value):
    if isinstance(value, dict):
        if set(value) == {"artifact"}:
            return MATERIALS[value["artifact"]]
        return {key: resolved(item) for key, item in value.items()}
    if isinstance(value, list):
        return [resolved(item) for item in value]
    return value


class InferenceTests(unittest.TestCase):
    def request(self, index=0):
        return resolved(deepcopy(DEFINITION["cases"][index]["inputs"]["request"]))

    def test_seven_fixed_cases_and_countermodel_path(self):
        for case in DEFINITION["cases"]:
            with self.subTest(case=case["id"]):
                request = resolved(case["inputs"]["request"])
                report = evaluate(request, {"java": JAVA})
                expected = case["checker"]["parameters"]["reference"]
                for key in ("status", "verdict"):
                    self.assertEqual(report[key], expected[key])
                self.assertEqual(report["scope"]["used"], expected["used"])
                self.assertEqual(
                    report["scope"]["missing"], expected.get("missing", [])
                )
                self.assertEqual(
                    report["scope"]["scientific_scope"], request["scientific_scope"]
                )
                self.assertEqual(report["scope"]["caller_basis"], request["basis"])
                self.assertIs(report["proof"], None)
                self.assertIs(
                    check({"request": request, "result": report}, {"java": JAVA}), True
                )

    def test_non_entailment_is_unknown_and_never_a_negative_fact(self):
        report = evaluate(self.request(2), {"java": JAVA})
        self.assertEqual(
            (report["status"], report["verdict"]), ("not_entailed", "unknown")
        )
        self.assertIn("negation has not been established", report["basis"])

    def test_inconsistent_ontology_does_not_entail_arbitrary_query(self):
        request = self.request(4)
        request["query"] = {
            "kind": "entailment",
            "individual": "urn:fixture:valve",
            "class": "urn:fixture:Open",
        }
        report = evaluate(request, {"java": JAVA})
        self.assertEqual(
            (report["status"], report["verdict"]), ("inconsistent", "unknown")
        )

    def test_unused_import_does_not_contaminate_selected_closure(self):
        request = self.request()
        request["imports"].append(self.request(4)["root"])
        report = evaluate(request, {"java": JAVA})
        self.assertEqual(report["verdict"], "pass")
        self.assertNotIn("urn:fixture:conflict", report["scope"]["used"])
        self.assertEqual(len(report["scope"]["documents"]), 3)

    def test_missing_nested_import_and_wrong_version_are_unknown(self):
        request = self.request()
        request["imports"][0]["document"] += (
            b"\n<urn:fixture:terms> <http://www.w3.org/2002/07/owl#imports> <urn:missing:nested> ."
        )
        report = evaluate(request, {"java": JAVA})
        self.assertEqual(report["status"], "missing_import")
        self.assertEqual(report["scope"]["missing"], ["urn:missing:nested"])
        request = self.request()
        request["imports"][0]["document"] = request["imports"][0]["document"].replace(
            b"ex:terms-v1", b"ex:terms-v2"
        )
        self.assertEqual(evaluate(request, {"java": JAVA})["status"], "missing_import")

    def test_ambiguous_ontology_and_identity_mismatch_are_unknown(self):
        request = self.request()
        request["imports"].append(deepcopy(request["imports"][0]))
        self.assertEqual(
            evaluate(request, {"java": JAVA})["status"], "ambiguous_ontology"
        )
        request = self.request()
        request["root"]["iri"] = "urn:wrong:identity"
        self.assertEqual(
            evaluate(request, {"java": JAVA})["status"], "ontology_identity_mismatch"
        )

    def test_cycle_in_declared_imports_terminates_and_preserves_reasoning(self):
        request = self.request()
        request["imports"][0]["document"] += (
            b"\n<urn:fixture:terms> <http://www.w3.org/2002/07/owl#imports> <urn:fixture:survey> ."
        )
        report = evaluate(request, {"java": JAVA})
        self.assertEqual(report["verdict"], "pass")
        self.assertEqual(len(report["scope"]["used"]), 2)

    def test_tampered_query_verdict_scope_and_engine_are_rejected(self):
        request = self.request()
        report = evaluate(request, {"java": JAVA})
        for key, value in (
            ("verdict", "fail"),
            ("query", {"kind": "consistency"}),
            ("scope", {}),
            ("engine", {}),
            ("proof", "fabricated"),
        ):
            with self.subTest(field=key):
                changed = {**report, key: value}
                self.assertEqual(
                    check({"request": request, "result": changed}, {"java": JAVA})[
                        "verdict"
                    ],
                    "fail",
                )

    def test_real_timeout_is_unknown(self):
        request = self.request()
        request["timeout_seconds"] = 0.001
        report = evaluate(request, {"java": JAVA})
        self.assertEqual((report["status"], report["verdict"]), ("timeout", "unknown"))

    def test_missing_import_never_calls_java_or_fetches_a_remote_document(self):
        request = self.request(5)
        request["root"]["document"] = request["root"]["document"].replace(
            b"ex:terms-v1", b"<https://example.invalid/remote.owl>"
        )
        with patch(
            "reasoning.subprocess.run", side_effect=AssertionError("must not execute")
        ):
            report = evaluate(request, {"java": JAVA})
        self.assertEqual(report["status"], "missing_import")

    def test_annotation_json_is_outside_logical_datatype_reasoning(self):
        for kind, expected in (
            ("AnnotationProperty", "pass"),
            ("DatatypeProperty", "unknown"),
        ):
            request = self.request(3)
            request["root"] = {
                "iri": "urn:json:ontology",
                "document": (
                    "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
                    "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n"
                    "<urn:json:ontology> a owl:Ontology .\n"
                    f"<urn:json:payload> a owl:{kind} .\n"
                    "<urn:json:item> a owl:NamedIndividual ; "
                    '<urn:json:payload> "{}"^^rdf:JSON .\n'
                ).encode(),
            }
            with self.subTest(kind=kind):
                self.assertEqual(evaluate(request, {"java": JAVA})["verdict"], expected)

    def test_driver_has_no_qualification_resources_and_returns_result(self):
        from noema import drivers

        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / ".noema").mkdir()
            (root / ".noema/runtimes.json").write_text(
                json.dumps({"semantic": sys.executable})
            )
            driver = DEFINITION["process"][0]["driver"]
            stored = dict(MATERIALS)

            def write(raw):
                ref = "sha256:" + sha256(raw).hexdigest()
                stored[ref] = raw
                return ref

            output = drivers.execute(
                driver,
                DEFINITION["cases"][0]["inputs"],
                directory=ROOT,
                project_root=root,
                read=stored.__getitem__,
                write=write,
            )
        self.assertEqual(set(output["value"]), {"result"})
        self.assertEqual(output["value"]["result"]["verdict"], "pass")
        self.assertEqual(
            set(output["environment"]["files"]),
            {"run.py", "reasoning.py", "Query.java"},
        )

    def test_public_component_qualification(self):
        from noema import api, components

        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            component = components.load(ROOT / "component.json")
            components.publish(component, root / "library")
            project = root / "project"
            project.mkdir()
            api.open_project(str(project), libraries=[str(root / "library")])
            api.operate(
                str(project),
                operation="configure_runtime",
                arguments={"profile": "semantic", "python": sys.executable},
            )
            result = api.qualify(
                str(project), {"id": component.id, "revision": component.revision}
            )
            self.assertTrue(result["passed"], result)
            self.assertEqual(result["case_count"], 7)


if __name__ == "__main__":
    unittest.main()
