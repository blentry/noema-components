"""Budget decisions must be supported by the metering record, not just a total."""

import json
import runpy
import unittest
from copy import deepcopy
from pathlib import Path

HERE = Path(__file__).resolve().parent


class CostCeilingTests(unittest.TestCase):
    def setUp(self):
        self.run_check = runpy.run_path(str(HERE / "run.py"))["run"]
        self.check = runpy.run_path(str(HERE / "check.py"))["check"]
        self.oracle = runpy.run_path(str(HERE / "oracle.py"))["check"]
        self.cases = json.loads((HERE / "cases.json").read_text())

    def test_limit_is_inclusive_and_negative_result_is_valid_evidence(self):
        for case, verdict in zip(self.cases, ("pass", "fail"), strict=True):
            inputs = {"request": case["request"], **case["inputs"]}
            params = {"scope": HERE.name, "inputs": inputs, "reference": case["expected"]}
            answer = inputs | self.run_check(inputs, {})
            self.assertEqual(answer["result"]["decision"]["verdict"], verdict)
            self.assertTrue(self.check(answer, {}))
            self.assertTrue(self.oracle(answer, params))
            damaged = deepcopy(answer)
            damaged["result"]["decision"]["verdict"] = "unknown"
            self.assertFalse(self.check(damaged, {}))
            self.assertFalse(self.oracle(damaged, params))

    def test_inconsistent_or_relabelled_bill_is_not_proof(self):
        case = self.cases[0]
        inputs = {"request": case["request"], **case["inputs"]}
        answer = inputs | self.run_check(inputs, {})
        for path, value in (
            (("bill", "inputs", "active", "grid_p_mw", 0), 0.01),
            (("bill", "request", "buy_price_per_kwh", 0), 0),
            (("bill", "inputs", "baseline", "mode"), "controlled"),
            (("bill", "value", "baseline_cost"), 0),
            (("bill", "value", "active_interval_cost", 0), 0),
            (("request", "max_active_cost"), True),
            (("result", "headroom"), float("nan")),
        ):
            with self.subTest(path=path):
                damaged = deepcopy(answer)
                ref = damaged
                for key in path[:-1]:
                    ref = ref[key]
                ref[path[-1]] = value
                self.assertFalse(self.check(damaged, {}))
