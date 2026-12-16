"""Analytic holds and failures that cannot be detected by dimensions alone."""

from copy import deepcopy
import json
from pathlib import Path
import runpy
import unittest


ROOT = Path(__file__).resolve().parent
CASES = json.loads((ROOT / "cases.json").read_bytes())
transition = runpy.run_path(str(ROOT / "resources/transition.py"))["transition"]
verify = runpy.run_path(str(ROOT / "check.py"))["check"]
oracle = runpy.run_path(str(ROOT / "oracle.py"))["check"]


def verified(model, value):
    return verify({"result": value}, {"inputs": {"request": model}})


class TransitionTests(unittest.TestCase):
    def test_analytic_values_and_independent_integration(self):
        for case in CASES:
            model = case["request"]
            value = transition(model)
            self.assertTrue(verified(model, value))
            parameters = {"reference": case["expected"], "atol": case["atol"]}
            self.assertTrue(oracle({"result": value}, parameters))
            value["F"][0][0] *= 0.75
            self.assertFalse(verified(model, value))
            self.assertFalse(oracle({"result": value}, parameters))

    def test_names_survive_reordering_but_not_swapped_columns(self):
        model = deepcopy(CASES[1]["request"])
        value = transition(model)
        model["channels"].reverse()
        self.assertEqual(value, transition(model))
        self.assertTrue(verified(model, value))
        g = value["G"]
        g["drift"], g["acceleration"] = g["acceleration"], g["drift"]
        self.assertFalse(verified(model, value))

    def test_result_remains_bound_to_units_time_and_conditions(self):
        model = CASES[1]["request"]
        for field, changed in (
            ("channel_units", {"acceleration": "m/s", "drift": "m/s^2"}),
            ("state_units", ["rad", "rad/s"]), ("dt_s", 250), ("hold", "foh"),
            ("conditions", []), ("G", {"drift": [0.25, 0]}),
        ):
            with self.subTest(field=field):
                self.assertFalse(verified(model, {**transition(model), field: changed}))

    def test_invalid_inputs(self):
        model = CASES[1]["request"]
        channel = model["channels"][0]
        for patch in (
            {"dt_s": 0}, {"dt_s": -0.01}, {"dt_s": True}, {"dt_s": float("inf")},
            {"hold": "foh"}, {"time_unit": "ms"}, {"state_units": ["m"]},
            {"A": [[0, 1], [True, 0]]}, {"A": [[0, 1], [0, float("nan")]]},
            {"channels": []}, {"channels": [channel] * 2}, {"conditions": ["  "]},
            {"channels": [{**channel, "name": ""}]}, {"channels": [{**channel, "unit": " "}]},
            {"channels": [{**channel, "column": [1]}]}, {"future": [1, 2]},
        ):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                transition({**model, **patch})
