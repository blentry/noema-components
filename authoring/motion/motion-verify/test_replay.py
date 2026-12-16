"""Negative, timing, and independent trace checks on small analytic systems."""

import json
from pathlib import Path
import runpy
import unittest
from copy import deepcopy
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parent
simulation = runpy.run_path(str(ROOT / "run.py"))
reference = runpy.run_path(str(ROOT / "check.py"))
run = simulation["run"]
verify = reference["check"]


class ReplayTests(unittest.TestCase):
    def setUp(self):
        case = json.loads((ROOT / "cases.json").read_bytes())[1]
        self.data = {"request": case["request"], **case["inputs"]}
        self.bench = self.data["request"]
        self.case = self.bench["cases"][0]

    def replay(self):
        result = run(self.data, {})
        self.assertTrue(verify(result, {"inputs": self.data}))
        return result["result"]

    def test_negative_pulse_first_boundary_of_window(self):
        result = self.replay()
        self.assertEqual(result["decision"]["verdict"], "fail")
        metrics = result["metrics"]["step"]
        self.assertAlmostEqual(metrics["settling_s"], 0.3)
        self.assertAlmostEqual(metrics["steady_fraction"], 0.1)
        self.assertAlmostEqual(metrics["overshoot_fraction"], 0.1)

    def test_program_uses_the_plant_once_per_case_even_when_retuning(self):
        self.bench["cases"].append({**self.case, "id": "second", "reference": 1})
        original = deepcopy(self.bench)
        resets, ticks = [], []

        def init():
            resets.append(None)
            return 0

        def step(state, time_s, target, measured):
            self.assertAlmostEqual(state * 0.1, time_s)
            ticks.append((state, target, measured))
            return state + 1, max(-10.0, min(10.0, 10 * (target - measured)))

        zoh = Mock(wraps=simulation["transition"])
        with patch.dict(simulation["bench"].__globals__, transition=zoh):
            trial = simulation["bench"](self.bench)
            self.bench["limits"]["settling_s"] = 0
            self.case["reference"] = 100
            report = trial(init, step)
            self.assertEqual(report, trial(init, step))
            self.assertEqual(zoh.call_count, 2)
            for call in zoh.call_args_list:
                channels = call.args[0]["channels"]
                self.assertEqual([v["name"] for v in channels], ["command", "disturbance"])
        self.assertEqual(len(resets), 4)
        self.assertEqual(len(ticks), 16)
        self.assertEqual(ticks[:2], [(0, -1, 0.0), (1, -1, -1.0)])
        self.assertEqual(ticks[4], (0, 1, 0.0))
        self.assertTrue(reference["verify_program"](original, init, step, report))
        report["traces"]["step"]["command"][0] = 0
        self.assertFalse(reference["verify_program"](original, init, step, report))

    def test_future_disturbance_cannot_reach_the_program(self):
        self.case["pulse"] = [2, 3, 1.0]
        self.bench["cases"].append({**self.case, "id": "other", "pulse": [2, 3, -1.0]})
        samples = []

        def step(state, t, r, y):
            samples.append((state, t, r, y))
            return state + 1, r - y

        report = simulation["bench"](self.bench)(int, step)
        self.assertEqual(samples[:3], samples[4:7])
        self.assertNotEqual(samples[3][-1], samples[7][-1])
        self.assertTrue(reference["verify_program"](self.bench, int, step, report))
        # An anticipatory command cannot be justified by this feedback program.
        report["traces"]["step"]["command"][1] += 1.0
        self.assertFalse(reference["verify_program"](self.bench, int, step, report))

    def test_swapped_held_forcings_fail_independent_replay(self):
        self.case["plant"]["e"] = [-2]
        original = simulation["transition"]

        def swapped(model):
            value = original(model)
            g = value["G"]
            g["command"], g["disturbance"] = g["disturbance"], g["command"]
            return value

        self.replay()
        with patch.dict(simulation["bench"].__globals__, transition=swapped):
            report = run(self.data, {})
        self.assertFalse(verify(report, {"inputs": self.data}))

    def test_mixed_command_units_rejected(self):
        second = deepcopy(self.case)
        second["id"] = "mismatch"
        second["plant"]["command_unit"] = "N m"
        self.bench["cases"].append(second)
        with self.assertRaises(ValueError):
            simulation["bench"](self.bench)

    def test_program_command_is_measured_as_applied(self):
        evaluate = simulation["bench"](self.bench)

        def over_limit(z, t, r, y):
            return z, 12.0

        report = evaluate(list, over_limit)
        self.assertEqual(report["traces"]["step"]["command"], [12.0] * 4)
        self.assertEqual(report["decision"]["verdict"], "fail")
        self.assertTrue(reference["verify_program"](self.bench, list, over_limit, report))
        for u in (float("nan"), float("inf"), True, "1"):
            with self.subTest(command=u), self.assertRaises(ValueError):
                evaluate(list, lambda *args: ([], u))

    def test_unsettled_at_end(self):
        self.case["pulse"] = [3, 4, 2.0]
        self.assertIsNone(self.replay()["metrics"]["step"]["settling_s"])

    def test_trace_integrity(self):
        for name in ("load", "command"):
            result = self.replay()
            result["traces"]["step"][name][-1] += 0.1
            self.assertFalse(verify({"result": result}, {"inputs": self.data}))

    def test_load_is_not_sensor(self):
        self.case["plant"].update(
            A=[[0, 0], [0, 0]],
            b=[1, 0],
            e=[0, 1],
            sense=[1, 0],
            load=[0, 1],
            state_units=["m", "m"],
        )
        trace = self.replay()["traces"]["step"]
        self.assertEqual(trace["command"], [-10, 0, 0, 0])
        self.assertEqual(trace["load"], [0, 0, -0.1, -0.1, -0.1])

    def test_cannot_swap_law_between_cases(self):
        self.data["controller"] = [self.data["controller"]] * 2
        with self.assertRaises(TypeError):
            run(self.data, {})

    def test_controller_period_and_bounds(self):
        for field, value in (("dt_s", 0.05), ("limit", 11)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                run({**self.data, "controller": {**self.data["controller"], field: value}}, {})

    def test_horizon_and_case_identity(self):
        self.bench["cases"].append(self.case)
        with self.assertRaises(ValueError):
            run(self.data, {})
        self.bench["cases"].pop()
        self.case["pulse"] = [2, 5, 1]
        with self.assertRaises(ValueError):
            run(self.data, {})
