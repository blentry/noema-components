from hashlib import sha256
import json
from pathlib import Path
import runpy
import unittest


HERE = Path(__file__).resolve().parents[1]


class ThresholdTests(unittest.TestCase):
    def test_occupied_and_setback_thresholds_and_equality(self):
        run = runpy.run_path(str(HERE / "run.py"))["run"]
        check = runpy.run_path(str(HERE / "check.py"))["check"]
        oracle = runpy.run_path(str(HERE / "oracle.py"))["check"]
        case = json.loads((HERE / "cases.json").read_bytes())[0]
        inputs = {"request": case["request"]}
        envelope = {**inputs, **run(inputs, {})}
        params = {"inputs": inputs, "reference": case["expected"]}
        policy = envelope["result"]["policy"]
        self.assertEqual(policy["digest"], "sha256:" + sha256((HERE / "run.py").read_bytes()).hexdigest())
        self.assertTrue(check(envelope, params))
        self.assertTrue(oracle(envelope, params))
        envelope["result"]["schedule"][0]["controls"]["oveHeaPumY_u"] = 0.85
        self.assertFalse(check(envelope, params))
        self.assertFalse(oracle(envelope, params))

    def test_invalid_temperatures_do_not_turn_into_off_commands(self):
        run = runpy.run_path(str(HERE / "run.py"))["run"]
        for invalid in (True, None, float("nan"), float("inf")):
            with self.subTest(value=invalid), self.assertRaises(ValueError):
                sample = {"time_s": 0, "predicted_zone_temperature_c": invalid, "occupied": True}
                run({"request": {"samples": [sample]}}, {})
