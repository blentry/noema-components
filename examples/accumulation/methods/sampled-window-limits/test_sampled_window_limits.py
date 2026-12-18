"""Synthetic samples only. Run from this directory or with unittest discovery."""

import json
import runpy
import subprocess
import unittest
from copy import deepcopy
from math import inf, nan, nextafter
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
COMPONENT = str(HERE / "component.json")
check = runpy.run_path(str(HERE / "check.py"))["check"]
run = runpy.run_path(str(HERE / "run.py"))["run"]


def example():
    return {
        "trajectory": {
            "hold": "zoh", "dt_s": 0.25, "channel_units": {"drive": "V"},
            "state_units": ["m", "A"], "conditions": ["fixture only"],
            "states": [[8, 1], [2, -2], [4, 1], [2, 1], [4, 3], [9, 2]],
        },
        "policy": {
            "dt_s": 0.25, "state_names": ["distance", "current"],
            "windows": [
                {"id": "middle", "state": "distance", "index": 0, "unit": "m",
                 "start_step": 1, "end_step": 4, "min": 2, "max": 4},
                {"id": "first", "state": "distance", "index": 0, "unit": "m",
                 "start_step": 0, "end_step": 0, "max": 8},
                {"id": "tail", "state": "current", "index": 1, "unit": "A",
                 "start_step": 2, "end_step": 5, "min": 1},
            ],
        },
    }


class SampledLimitsTests(unittest.TestCase):
    def assert_rejected(self, inputs):
        output = run(inputs, {})
        self.assertEqual(output["report"]["verdict"], "unknown")
        self.assertEqual(output["report"]["windows"], [])
        self.assertTrue(output["report"]["reason"])
        self.assertFalse(check({**inputs, **output}, {}))
        # A plausible but stale success must not be accepted for invalid inputs.
        self.assertFalse(check({**inputs, **run(example(), {})}, {}))

    def test_closed_windows_ties_and_absolute_steps(self):
        inputs = example()
        output = run(inputs, {})
        self.assertTrue(check({**inputs, **output}, {}))
        report = output["report"]
        self.assertEqual(report["conditions"], ["fixture only"])
        self.assertEqual(report["physical_applicability"], "unknown")
        self.assertEqual(report["verdict"], "pass")
        self.assertEqual(len(report["windows"]), 3)
        extrema = [(2, 1, 4, 2), (8, 0, 8, 0), (1, 2, 3, 4)]
        for row, policy, (low, first_low, high, first_high) in zip(
            report["windows"], inputs["policy"]["windows"], extrema, strict=True
        ):
            self.assertEqual(row, {**policy, "min_value": low, "min_step": first_low,
                                   "max_value": high, "max_step": first_high,
                                   "first_violation": None, "verdict": "pass"})

    def test_first_breach_not_largest_and_no_epsilon(self):
        inputs = example()
        inputs["trajectory"]["states"][1][0] = nextafter(2.0, -inf)
        inputs["trajectory"]["states"][3][0] = -8
        inputs["trajectory"]["states"][4][0] = 6
        original = deepcopy(inputs)
        output = run(inputs, {})
        self.assertTrue(check({**inputs, **output}, {}))
        self.assertEqual(inputs, original)
        report = output["report"]
        self.assertEqual(report["verdict"], "fail")
        self.assertEqual([w["verdict"] for w in report["windows"]], ["fail", "pass", "pass"])
        row = report["windows"][0]
        self.assertEqual(row["first_violation"], 1)
        self.assertEqual((row["min_step"], row["max_step"]), (3, 4))

    def test_no_missing_inputs_or_policy_fields(self):
        for key in ("trajectory", "policy"):
            inputs = example()
            del inputs[key]
            self.assert_rejected(inputs)
            for field in example()[key]:
                with self.subTest(key=key, field=field):
                    inputs = example()
                    del inputs[key][field]
                    self.assert_rejected(inputs)
        for field in example()["policy"]["windows"][1]:
            with self.subTest(field=field):
                inputs = example()
                del inputs["policy"]["windows"][1][field]
                self.assert_rejected(inputs)

    def test_bad_metadata_and_nonfinite_or_incomplete_rows(self):
        bad = {
            "trajectory": [
                {"dt_s": 0}, {"dt_s": "0.25"}, {"dt_s": nextafter(0.25, inf)},
                {"hold": "linear"}, {"conditions": None}, {"conditions": [""]},
                {"state_units": ["m"]}, {"state_units": ["m", "mA"]},
                {"state_names": ["current", "distance"]}, {"channel_units": []},
                {"states": []}, {"states": [[0], [1]]},
            ],
            "policy": [
                {"state_names": ["distance", "distance"]}, {"state_names": ["", "current"]},
                {"state_names": ["current", "distance"]}, {"windows": []}, {"dt_s": True},
                {"windows": [None]}, {"interpolate": True},
            ],
        }
        for key, changes in bad.items():
            for change in changes:
                with self.subTest(key=key, change=change):
                    inputs = example()
                    inputs[key].update(change)
                    self.assert_rejected(inputs)
        for value in (inf, -inf, nan, None, True, "2"):
            with self.subTest(value=value):
                inputs = example()
                # Even an invalid value on an unqueried coordinate must be noticed.
                inputs["trajectory"]["states"][0][1] = value
                self.assert_rejected(inputs)

    def test_reject_invalid_windows_without_partial_success(self):
        for change in (
            {"id": "middle"}, {"id": " "}, {"index": False}, {"index": 2}, {"index": 0},
            {"state": "distance"}, {"unit": "mA"}, {"start_step": -1}, {"start_step": 2.0},
            {"start_step": True}, {"end_step": 6}, {"end_step": 1}, {"end_step": 4.5},
            {"max": 0}, {"min": False}, {"max": nan}, {"max": inf}, {"min": "1"},
            {"min": None}, {"max": None}, {"margin": 0.01},
        ):
            with self.subTest(change=change):
                inputs = example()
                inputs["policy"]["windows"][-1].update(change)
                self.assert_rejected(inputs)

    def test_scanner_rejects_tampering(self):
        inputs = example()
        correct = run(inputs, {})["report"]
        for change in (
            {"verdict": "fail"}, {"conditions": []}, {"physical_applicability": "pass"},
            {"windows": correct["windows"][:-1]}, {"windows": correct["windows"][::-1]},
        ):
            with self.subTest(change=change):
                self.assertFalse(check({**inputs, "report": {**correct, **change}}, {}))
        for change in (
            {"min_step": 3}, {"max_step": 4}, {"min_value": 3}, {"max_value": 5},
            {"min_step": True}, {"first_violation": 0}, {"verdict": "fail"},
            {"max": 5}, {"id": "other"}, {"start_step": 2}, {"unit": "mm"},
        ):
            with self.subTest(change=change):
                forged = deepcopy(correct)
                forged["windows"][0].update(change)
                self.assertFalse(check({**inputs, "report": forged}, {}))

    def test_fixed_oracle_rejects_corrupt_report_and_reference(self):
        oracle = runpy.run_path(str(HERE / "oracle.py"))["check"]
        for case in json.loads(Path(COMPONENT).read_bytes())["cases"]:
            with self.subTest(case=case["id"]):
                output = run(case["inputs"], {})
                parameters = case["checker"]["parameters"]
                self.assertTrue(oracle(output, parameters))
                forged = {**output["report"], "conditions": ["not the original conditions"]}
                self.assertFalse(oracle({"report": forged}, parameters))
                self.assertFalse(oracle(output, {"reference": forged}))


class ComponentTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory(dir="/tmp")
        self.addCleanup(directory.cleanup)
        self.workspace = Path(directory.name)
        root = self.workspace / "project"
        root.mkdir()
        self.project = str(root)

    def test_held_sequence_contract_is_exact(self):
        upstream = HERE.parents[3] / "authoring/studies/held-sequence/component.json"
        offered = json.loads(upstream.read_bytes())["outputs"]["trajectory"]
        del offered["binding"]
        declared = json.loads(Path(COMPONENT).read_bytes())["inputs"]
        self.assertEqual(declared["trajectory"], offered)

    def test_public_qualification_and_recheck(self):
        from noema import api

        expected = {
            "closed-and-tied": ("pass", "pass"),
            "two-sided-breach": ("pass", "fail"),
            "units-disagree": ("fail", "unknown"),
        }
        receipt = api.qualify(self.project, COMPONENT)
        self.assertTrue(receipt["passed"], receipt)
        self.assertEqual(receipt["case_count"], len(expected))
        self.assertEqual({r["case"] for r in receipt["cases"]}, set(expected))
        for row in receipt["cases"]:
            self.assertEqual(row["checks"], [True])
            current = api.inspect(self.project, run=row["run"], current=True)["current"]
            self.assertTrue(current["integrity"]["ok"], current["integrity"])
            self.assertEqual(current["integrity"]["verified_steps"], 2)
            self.assertEqual(current["changes"], [])
            self.assertFalse(current["reexecuted"])
            judgments = {j["id"]: j for j in current["now"]}
            self.assertTrue(judgments["integrity"]["required"])
            self.assertFalse(judgments["result"]["required"])
            self.assertEqual((judgments["integrity"]["verdict"], judgments["result"]["verdict"]),
                             expected[row["case"]])

    def test_source_conditions_and_assumptions_survive_recheck(self):
        from noema import api

        receipt = api.advance(
            self.project, request="conditions", component=COMPONENT, inputs=example(),
            sources={"trajectory": {"conditions": ["trace pending"]},
                     "policy": {"conditions": ["limits provisional"]}}, detail=True,
        )
        self.assertIsNone(receipt["acceptance"]["accepted"])
        self.assertEqual(set(receipt["conditions"]), {"trace pending", "limits provisional"})
        current = api.operate(self.project, operation="recheck", arguments={"run": receipt["run"]})
        self.assertTrue(current["integrity"]["ok"], current["integrity"])
        self.assertEqual(current["changes"], [])
        result = next(j for j in current["now"] if j["id"] == "result")
        self.assertEqual((result["verdict"], result["conclusion"]), ("conditional", "pass"))
        self.assertEqual({item["condition"] for item in result["conditions"]},
                         {"trace pending", "limits provisional", "fixture only"})

    def test_standalone_limits_delivery(self):
        from noema import api

        output = self.workspace / "delivered"
        delivery = api.operate(self.project, operation="deliver", arguments={
            "component": COMPONENT, "group": "limits", "destination": str(output),
        })
        group, = delivery["groups"]
        self.assertEqual(group["group"], "limits")
        entry = output / group["entry"]
        self.assertEqual(entry.read_bytes(), (HERE / "run.py").read_bytes())
        self.assertEqual((entry.parent / "check.py").read_bytes(), (HERE / "check.py").read_bytes())
        process = subprocess.run(
            ["/usr/bin/python3", "-I", "-B", "-S", "-c", """
import json, runpy, sys
inputs = json.load(sys.stdin)
output = runpy.run_path('run.py')['run'](inputs, {})
assert runpy.run_path('check.py')['check']({**inputs, **output}, {})
print(json.dumps(output))
"""], cwd=entry.parent, input=json.dumps(example()), text=True, capture_output=True, check=True,
        )
        self.assertEqual(json.loads(process.stdout), run(example(), {}))


if __name__ == "__main__":
    unittest.main()
