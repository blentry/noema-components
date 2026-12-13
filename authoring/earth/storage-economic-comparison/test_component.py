"""Independent meter references, crossed scenarios and fixed-trace repricing."""

import json
import runpy
import unittest
from copy import deepcopy
from pathlib import Path

HERE = Path(__file__).resolve().parent


class SettlementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = json.loads((HERE / "cases.json").read_text())
        cls.run_cost = staticmethod(runpy.run_path(str(HERE / "run.py"))["run"])
        cls.check = staticmethod(runpy.run_path(str(HERE / "check.py"))["check"])
        cls.oracle = staticmethod(runpy.run_path(str(HERE / "oracle.py"))["check"])

    def setUp(self):
        case = self.cases[0]
        self.inputs = deepcopy({"request": case["request"], **case["inputs"]})

    def test_fixed_cases_and_mutations(self):
        for case in self.cases:
            inputs = {"request": case["request"], **case["inputs"]}
            parameters = {"inputs": inputs, "scope": HERE.name, "reference": case["expected"]}
            outputs = inputs | self.run_cost(inputs, {})
            self.assertTrue(self.check(outputs, {}))
            self.assertTrue(self.oracle(outputs, parameters))
            for field in ("active_cost", "baseline_cost", "savings", "active_interval_cost"):
                damaged = deepcopy(outputs)
                damaged["result"][field] = -12.5
                self.assertFalse(self.check(damaged, {}))
                self.assertFalse(self.oracle(damaged, parameters))

    def test_flat_negative_tariff_reprices_frozen_power_both_ways(self):
        inputs = self.inputs
        inputs["request"].update(buy_price_per_kwh=[-2] * 3, sell_price_per_kwh=[-4] * 3)
        inputs["active"]["status"] = "rejected"
        before = deepcopy(inputs)
        result = self.run_cost(inputs, {})["result"]
        self.assertAlmostEqual(result["active_cost"], -3.100044595351, places=7)
        self.assertEqual(result["operating_status"], "rejected")
        self.assertTrue(self.check(inputs | {"result": result}, {}))
        self.assertEqual(inputs, before)

    def test_incompatible_fixed_inputs_rejected(self):
        original = self.run_cost(self.inputs, {})
        for path, value in (
            (("baseline", "network", "loads", 0, "p_mw"), 0.0011),
            (("baseline", "storage_bus"), "grid"),
            (("baseline", "clock_s", 1), 1799),
            (("request", "clock_s", 1), 1799),
            (("baseline", "mode"), "controlled"),
            (("active", "grid_p_mw", 0), True),
            (("active", "grid_p_mw", 0), float("nan")),
            (("request", "sell_price_per_kwh", 1), 101),
            (("request", "buy_price_per_kwh"), [1]),
            (("baseline", "grid_p_mw"), []),
        ):
            changed = deepcopy(self.inputs)
            item = changed
            for key in path[:-1]:
                item = item[key]
            item[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.run_cost(changed, {})
            self.assertFalse(self.check(changed | original, {}))
