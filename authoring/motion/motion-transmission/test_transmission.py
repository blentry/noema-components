"""Protect the separation between design, measurement and load-side evidence."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import runpy
import unittest


ROOT = Path(__file__).resolve().parent


def component(key, name="run"):
    return runpy.run_path(str(ROOT.parent / key / (name + ".py")))[name]


def example(key):
    return json.loads((ROOT.parent / key / "cases.json").read_bytes())[0]["request"]


class TransmissionTests(unittest.TestCase):
    def setUp(self):
        self.request = example("motion-transmission")
        self.response = component("motion-transmission")({"request": self.request}, {})
        self.design = self.response["result"]["design"]
        self.bench = self.response["result"]["bench"]

    def valid(self):
        verify = component("motion-transmission", "check")
        return verify(self.response, {"inputs": {"request": self.request}})

    def test_measurement_substitution(self):
        self.assertTrue(self.valid())
        self.design["nominal"]["sense"] = self.design["nominal"]["load"]
        self.assertFalse(self.valid())

    def test_internal_torques_are_opposite(self):
        self.bench["cases"][0]["plant"]["A"][3][0] *= -1
        self.assertFalse(self.valid())

    def test_pulse_applied_to_wrong_shaft(self):
        plant = self.bench["cases"][1]["plant"]
        plant["e"] = plant["b"]
        self.assertFalse(self.valid())

    def test_rigid_carriage_is_not_a_rotor(self):
        for key in ("motion-linear", "motion-rotary"):
            data = example(key)
            result = component(key)({"request": data}, {})
            verify = component(key, "check")
            self.assertTrue(verify(result, {"inputs": {"request": data}}))
            result["result"]["bench"]["cases"][0]["plant"]["command_unit"] = "N m" if key == "motion-linear" else "N"
            self.assertFalse(verify(result, {"inputs": {"request": data}}))

    def test_scenario_change_does_not_reach_design(self):
        changed = deepcopy(self.request)
        changed["cases"][1].update(stiffness=7.5, pulse=[33, 45, -0.01])
        model = component("motion-transmission")({"request": changed}, {})["result"]
        self.assertNotEqual(self.bench, model["bench"])
        self.assertEqual(self.design, model["design"])
        design = component("motion-design")
        self.assertEqual(design({"request": self.design}, {}), design({"request": model["design"]}, {}))

    def test_rigid_failure_and_redesign_with_same_drive_observations(self):
        path = ROOT / "incumbent.py"
        self.assertEqual(sha256(path.read_bytes()).hexdigest(),
                         "34d9585bbded3db922608bbc516fb9bbea4887f09e2f066841f8afeeba7e1321")
        original = runpy.run_path(str(path))
        rotor = component("motion-rotary")({"request": example("motion-rotary")}, {})["result"]
        candidates = [original]
        for model in (rotor["design"], self.design):
            law = component("motion-design")({"request": model}, {})["result"]
            program = {}
            exec(law["program"], program)
            candidates.append(program)
        reference = runpy.run_path(str(ROOT.parent / "motion-verify/check.py"))["reference"]
        for case in self.bench["cases"]:
            for index, program in enumerate(candidates):
                with self.subTest(case=case["id"], controller=index):
                    trace, score = reference(case, self.bench, program["init"], program["step"])
                    self.assertEqual(len(trace["load"]), 401)
                    self.assertEqual(len(trace["command"]), 400)
                    self.assertLessEqual(score["peak_command"], 5)
                    self.assertEqual(score["passed"], index == 2)
                    if index < 2:
                        self.assertGreater(score["overshoot_fraction"], 0.2)
