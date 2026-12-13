import importlib.util
import copy
import json
import sys
import unittest
from pathlib import Path


COMPONENT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class BoptestClosedLoopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runner = load("closed_loop_run", COMPONENT / "run.py")
        cls.checker = load("closed_loop_check", COMPONENT / "check.py")
        cls.oracle = load("closed_loop_oracle", COMPONENT / "oracle.py")
        cls.case, cls.alternative = json.loads((COMPONENT / "cases.json").read_text())
        cls.request = dict(cls.case["request"])
        cls.request["ifc_path"] = "resources/Two-Zone-IFC4.ifc"
        cls.inputs = {"request": cls.request, **cls.case["inputs"]}
        cls.output = cls.runner.run(cls.inputs, {})
        cls.envelope = {**cls.inputs, **cls.output}

    def test_ifc_baseline_feedback_and_clock_fault_match_replay_reference(self):
        envelope = copy.deepcopy(self.envelope)
        self.assertTrue(self.checker.check(envelope, {}))
        self.assertTrue(self.oracle.check(envelope, {
            "reference": self.case["expected"],
            "inputs": self.inputs,
            "scope": "BOPTEST bundled Brussels full-day baseline-feedback-clock-error replay",
            "atol": self.case["atol"],
            "rtol": self.case["rtol"],
        }))
        scenarios = {item["scenario"]: item for item in self.output["result"]["scenarios"]}
        self.assertEqual(len(scenarios["baseline"]["series"]), 97)
        self.assertEqual(scenarios["clock_fault"]["metrics"]["rejected_sensor_samples"], 56)
        self.assertNotEqual(
            scenarios["feedback"]["metrics"]["electricity_kwh"],
            scenarios["baseline"]["metrics"]["electricity_kwh"],
        )

    def test_checker_rejects_weather_altered_between_scenarios(self):
        envelope = copy.deepcopy(self.envelope)
        envelope["result"]["scenarios"][1]["series"][1]["time_s"] = 901
        self.assertFalse(self.checker.check(envelope, {}))

    def test_different_controller_cannot_inherit_proportional_results(self):
        envelope = copy.deepcopy(self.envelope)
        envelope["policy"] = {"controller": "threshold", "digest": "sha256:" + "0" * 64}
        self.assertFalse(self.checker.check(envelope, {}))
        self.assertFalse(self.oracle.check(envelope, {
            "reference": self.case["expected"],
            "inputs": {"request": self.request, "policy": envelope["policy"]},
            "scope": "BOPTEST bundled Brussels full-day baseline-feedback-clock-error replay",
            "atol": self.case["atol"], "rtol": self.case["rtol"],
        }))

    def test_same_plant_new_policy_requires_its_own_case(self):
        inputs = {"request": self.request, **self.alternative["inputs"]}
        alternate = {**inputs, **self.runner.run(inputs, {})}
        self.assertTrue(self.checker.check(alternate, {}))
        params = {
            "inputs": inputs,
            "scope": "BOPTEST bundled Brussels full-day baseline-feedback-clock-error replay",
            "reference": self.alternative["expected"],
        }
        self.assertTrue(self.oracle.check(alternate, params))
        self.assertFalse(self.oracle.check(alternate, dict(params, reference=self.case["expected"])))
        self.assertEqual([s["policy_calls"] for s in alternate["result"]["scenarios"]], [0, 96, 96])
        original = self.output["result"]["scenarios"]
        changed = alternate["result"]["scenarios"]
        self.assertEqual(original[0], changed[0])
        self.assertNotEqual(original[1]["series"], changed[1]["series"])
        alternate["result"]["scenarios"] = original
        self.assertFalse(self.checker.check(alternate, {}))

    def test_no_implicit_default_or_swapped_digest(self):
        with self.assertRaises(ValueError):
            self.runner.run({"request": self.request}, {})
        wrong = dict(self.inputs["policy"], digest=self.alternative["inputs"]["policy"]["digest"])
        with self.assertRaises(ValueError):
            self.runner.run(dict(self.inputs, policy=wrong), {})

    def test_checker_rejects_unmarked_stale_sensor_data(self):
        envelope = copy.deepcopy(self.envelope)
        clock_trace = next(
            item["control_trace"] for item in envelope["result"]["scenarios"]
            if item["scenario"] == "clock_fault"
        )
        clock_trace[40]["sensor_accepted"] = True
        self.assertFalse(self.checker.check(envelope, {}))


if __name__ == "__main__":
    unittest.main()
