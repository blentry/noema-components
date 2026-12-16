"""Focused checks for three mathematical methods and their public contracts."""

import json
import unittest
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory

from noema import api, components, drivers

ROOT = Path(__file__).parent
NAMES = ("integer-affine", "measurement-guard-band", "finite-population")


class MethodsTests(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.project = Path(self.temporary.name)
        self.definitions = {
            name: json.loads((ROOT / name / "component.json").read_bytes())
            for name in NAMES
        }
        self.blobs = {}
        for name, definition in self.definitions.items():
            for source in definition["materials"].values():
                self.save((ROOT / name / source).read_bytes())

    def save(self, raw):
        ref = "sha256:" + sha256(raw).hexdigest()
        self.blobs[ref] = raw
        return ref

    def evaluate(self, name, case=0, values=None):
        definition = self.definitions[name]
        values = deepcopy(values or definition["cases"][case]["inputs"])
        run = definition["process"][0]["driver"]
        check = definition["process"][1]["driver"]
        outcome = drivers.execute(
            run,
            values,
            directory=ROOT / name,
            project_root=self.project,
            read=self.blobs.__getitem__,
            write=self.save,
        )
        report = outcome["value"]["result"]
        checked = drivers.execute(
            check,
            {**values, "report": report},
            directory=ROOT / name,
            project_root=self.project,
            read=self.blobs.__getitem__,
            write=self.save,
        )
        self.assertIs(checked["value"], True, (name, values, report, checked))
        self.assertEqual(set(outcome["environment"]["files"]), {"run.py"})
        return report

    def test_nine_separate_mathematical_case_references(self):
        for name in NAMES:
            for index, case in enumerate(self.definitions[name]["cases"]):
                with self.subTest(method=name, case=case["id"]):
                    report = self.evaluate(name, index)
                    verified = drivers.execute(
                        case["checker"],
                        {"report": report},
                        directory=ROOT / name,
                        project_root=self.project,
                        read=self.blobs.__getitem__,
                        write=self.save,
                    )
                    self.assertIs(verified["value"], True)

    def test_affine_contract_subject_source_and_witness_are_all_required(self):
        base = self.definitions["integer-affine"]["cases"][0]["inputs"]
        mutations = [
            lambda v: v["request"].update(min=5, max=0),
            lambda v: v["request"].update(witness=True),
            lambda v: v["request"].update(witness_subject="urn:other:subject"),
            lambda v: v["request"]["input_contract"].update(min=1),
            lambda v: v["request"]["output_contract"].update(max=13),
            lambda v: v.update(actual=True),
        ]
        for mutate in mutations:
            values = deepcopy(base)
            mutate(values)
            self.assertEqual(
                self.evaluate("integer-affine", values=values)["decision"]["verdict"],
                "unknown",
            )

    def test_affine_fragment_is_inspected_without_executing_caller_code(self):
        base = self.definitions["integer-affine"]["cases"][0]["inputs"]
        marker = self.project / "should-not-exist"
        sources = [
            f"def run(v,p):\n    return {{'y': open({str(marker)!r}, 'w').write('bad')}}\n".encode(),
            b"def run(v,p): return {'y':v['request']['x'] * v['request']['x']}\n",
            b"def run(v,p): return {'y':v['request']['x'] / 2}\n",
            b"def run(v,p): return {'y':v['request']['x'] + 2.0}\n",
            b"@unknown\ndef run(v,p): return {'y':8}\n",
            b"def run(v,p):\n    v['request']['x'] = 2\n    return {'y':8}\n",
            b"def run(v,p): return {'y':8, 'other':3}\n",
        ]
        for source in sources:
            values = deepcopy(base)
            values["request"]["source"] = {"artifact": self.save(source)}
            self.assertEqual(
                self.evaluate("integer-affine", values=values)["decision"]["verdict"],
                "unknown",
            )
        self.assertFalse(marker.exists())

    def test_negative_coefficient_and_affine_cancellation(self):
        values = deepcopy(self.definitions["integer-affine"]["cases"][0]["inputs"])
        values["request"].pop("subject")
        values["request"].pop("witness_subject")
        source = b"def run(v,p): return {'y': 14 - 3*v['request']['x']}\n"
        values["request"]["source"] = {"artifact": self.save(source)}
        report = self.evaluate("integer-affine", values=values)
        self.assertEqual(report["certificate"]["coefficient"], "-3")
        values["request"]["source"] = {
            "artifact": self.save(
                b"def run(v,p): return {'y':(v['request']['x']-v['request']['x'])*v['request']['x']+8}\n"
            )
        }
        self.assertEqual(
            self.evaluate("integer-affine", values=values)["certificate"][
                "coefficient"
            ],
            "0",
        )

    def test_measurement_rejects_coordinate_calibration_and_known_lineage_conflicts(
        self,
    ):
        base = self.definitions["measurement-guard-band"]["cases"][0]["inputs"]
        mutations = [
            lambda v: v["actual"].update(unit="mV"),
            lambda v: v["actual"].update(subject="urn:other:sample"),
            lambda v: v["actual"]["coordinates"].update(role="difference"),
            lambda v: v["actual"].update(acquisitions=["obs-1"]),
            lambda v: v["actual"].update(acquisitions=[]),
            lambda v: v["request"]["calibration"].update(instrument="meter-2"),
            lambda v: v["request"]["uncertainty"].update(bound="-0.1"),
            lambda v: v["request"]["uncertainty"].update(acquisition="obs-2"),
            lambda v: v["request"]["measurement"].update(simulation=True),
        ]
        for mutate in mutations:
            values = deepcopy(base)
            mutate(values)
            report = self.evaluate("measurement-guard-band", values=values)
            self.assertEqual(report["decision"]["code"], "invalid_measurement")
            self.assertEqual(report["physical_validation"]["verdict"], "unknown")

    def test_guard_band_and_affine_do_not_assert_physical_or_deployment_proof(self):
        affine = self.evaluate("integer-affine")
        measured = self.evaluate("measurement-guard-band")
        self.assertEqual(affine["decision"]["verdict"], "pass")
        self.assertEqual(affine["execution_binding"]["verdict"], "unknown")
        self.assertEqual(measured["decision"]["verdict"], "pass")
        self.assertEqual(measured["physical_validation"]["verdict"], "unknown")

    def test_sampling_rejects_changed_population_order_ids_outcomes_and_booleans(self):
        base = self.definitions["finite-population"]["cases"][0]["inputs"]
        mutations = [
            lambda v: v["actual"]["observations"][0].update(success=1),
            lambda v: v["actual"]["population"].reverse(),
            lambda v: v["actual"]["observations"].pop(),
            lambda v: v["request"]["parameters"].update(sample_ids=["u2", "u1", "u3"]),
            lambda v: v["request"]["parameters"].update(
                population_ref="sha256:" + "0" * 64
            ),
            lambda v: v["request"]["parameters"].update(alpha=1),
            lambda v: v["request"]["parameters"].update(minimum_fraction=0),
        ]
        for mutate in mutations:
            values = deepcopy(base)
            mutate(values)
            report = self.evaluate("finite-population", values=values)
            self.assertEqual(report["decision"]["verdict"], "unknown")
            self.assertNotIn("certificate", report)

    def test_hypergeometric_matches_exhaustive_small_population_count(self):
        base = self.definitions["finite-population"]["cases"][2]["inputs"]
        for draws in (1, 2, 3, 4, 5):
            values = deepcopy(base)
            sample = {
                "population": ["u1", "u2", "u3", "u4", "u5"],
                "observations": [
                    {"id": f"u{i + 1}", "success": i < min(draws, 2)}
                    for i in range(draws)
                ],
            }
            values["actual"] = sample
            values["request"]["sample"] = {
                "artifact": self.save(json.dumps(sample).encode())
            }
            values["request"]["parameters"]["sample_ids"] = [
                row["id"] for row in sample["observations"]
            ]
            report = self.evaluate("finite-population", values=values)
            outcomes = list(combinations(range(5), draws))
            successes = min(draws, 2)
            count = sum(
                sum(i < 2 for i in selected) >= successes for selected in outcomes
            )
            self.assertEqual(
                Fraction(report["certificate"]["pValue"]),
                Fraction(count, len(outcomes)),
            )
            self.assertEqual(
                report["certificate"]["inference"], "conditional_on_sampling_design"
            )

    def test_checker_rejects_removed_sampling_conditions_or_altered_certificate(self):
        for name in NAMES:
            values = deepcopy(self.definitions[name]["cases"][0]["inputs"])
            report = self.evaluate(name, values=values)
            if name == "finite-population":
                report["decision"].pop("conditions")
            elif name == "integer-affine":
                report["certificate"]["coefficient"] = "999"
            else:
                report["comparison"]["residual"] = "0"
            outcome = drivers.execute(
                self.definitions[name]["process"][1]["driver"],
                {**values, "report": report},
                directory=ROOT / name,
                project_root=self.project,
                read=self.blobs.__getitem__,
                write=self.save,
            )
            self.assertIs(outcome["value"], False)

    def test_three_public_qualifications_nine_cases(self):
        library = self.project / "library"
        project = self.project / "engineering"
        project.mkdir()
        api.open_project(str(project), libraries=[str(library)])
        for name in NAMES:
            selected = components.load(ROOT / name / "component.json")
            components.publish(selected, library)
            result = api.qualify(
                str(project), {"id": selected.id, "revision": selected.revision}
            )
            self.assertTrue(result["passed"], result)
            self.assertEqual(result["case_count"], 3)


if __name__ == "__main__":
    unittest.main()
