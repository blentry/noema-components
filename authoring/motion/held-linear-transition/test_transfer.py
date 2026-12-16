"""Reject invalid uses of a checked transition and inconsistent trajectory evidence."""

from copy import deepcopy
import json
from pathlib import Path
from runpy import run_path
import unittest


ROOT = Path(__file__).resolve().parent
EXAMPLE = ROOT.parent / "transfer"
MODEL = json.loads((EXAMPLE / "problem.json").read_bytes())
transition = run_path(str(ROOT / "resources/transition.py"))["transition"]
transition_check = run_path(str(ROOT / "check.py"))["check"]
propagate = run_path(str(EXAMPLE / "propagate.py"))["run"]
sequence_check = run_path(str(EXAMPLE / "check_sequence.py"))["check"]
whole_check = run_path(str(EXAMPLE / "check_joint.py"))["check"]


class TransferTests(unittest.TestCase):
    def setUp(self):
        self.sequence = deepcopy(MODEL["sequence"])
        self.request = deepcopy(MODEL["model"])
        self.value = transition(self.request)
        self.inputs = {"report": {"request": self.request, "value": self.value}, "sequence": self.sequence}

    def evidence(self):
        result = propagate(self.inputs, {})
        return {**self.inputs, **result, "request": self.request}

    def check_transition(self, data):
        return transition_check({"result": data["report"]["value"]}, {"inputs": {"request": data["request"]}})

    def test_joint_result_satisfies_both_members_and_the_whole_call(self):
        data = self.evidence()
        self.assertTrue(self.check_transition(data))
        self.assertTrue(sequence_check(data, {}))
        self.assertTrue(whole_check(data, {}))

    def test_zero_inputs_hide_swapped_channels_from_the_whole_call(self):
        self.sequence["samples"] = [{"current": 0, "load": 0} for _ in self.sequence["samples"]]
        original = self.evidence()["trajectory"]
        g = self.value["G"]
        self.assertNotEqual(g["current"], g["load"])
        g["current"], g["load"] = g["load"], g["current"]
        data = self.evidence()
        self.assertEqual(data["trajectory"], original)
        self.assertTrue(sequence_check(data, {}))
        self.assertTrue(whole_check(data, {}))
        self.assertFalse(self.check_transition(data))

    def test_wrong_sequence(self):
        for change in (
            {"dt_s": 0.1}, {"hold": "foh"}, {"state_units": ["deg", "deg/s"]},
            {"channel_units": {"current": "N m", "load": "A"}},
            {"samples": [{"current": 2}]}, {"samples": [{"current": True, "load": 0}]},
            {"samples": []}, {"initial": [1]}, {"future": [1, 2]},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                propagate({**self.inputs, "sequence": {**self.sequence, **change}}, {})

    def test_only_later_states_respond_to_new_input(self):
        previous = self.evidence()["trajectory"]["states"]
        self.sequence["samples"][3]["load"] = 1
        changed = self.evidence()["trajectory"]["states"]
        self.assertEqual(previous[:4], changed[:4])
        self.assertNotEqual(previous[4], changed[4])

    def test_swapped_columns_may_obey_recurrence_but_not_the_continuous_model(self):
        g = self.value["G"]
        g["current"], g["load"] = g["load"], g["current"]
        data = self.evidence()
        self.assertTrue(sequence_check(data, {}))
        self.assertFalse(whole_check(data, {}))

    def test_check_every_state_and_preserve_assumptions(self):
        for checker in (sequence_check, whole_check):
            data = self.evidence()
            self.assertTrue(checker(data, {}))
            for key in ("conditions", "states"):
                corrupted = deepcopy(data)
                corrupted["trajectory"][key].pop()
                self.assertFalse(checker(corrupted, {}))
            data["trajectory"]["states"][2][0] += 0.01
            self.assertFalse(checker(data, {}))
