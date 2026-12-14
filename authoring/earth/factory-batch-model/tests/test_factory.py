"""The linear relaxation is not an executable batch order."""

import importlib.util
import json
import unittest
from pathlib import Path

from check import check
from oracle import check as compare
from run import run


def method(key):
    path = Path(__file__).resolve().parents[2] / key / "run.py"
    spec = importlib.util.spec_from_file_location(key, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.run


class FactoryTests(unittest.TestCase):
    def setUp(self):
        self.request = {"order_batches": 2, "available_hours": 3}

    def test_only_the_budget_changes_not_the_proof_method(self):
        solve = method("finite-linear-solve")
        prove = method("finite-linear-proof")
        for hours, make, buy, bound, basis in [
            (3, 1, 1, "5/2", "integer_ceiling"),
            (4, 2, 0, 2, "matching_bound"),
            (0, 0, 2, 4, "matching_bound"),
        ]:
            with self.subTest(hours=hours):
                request = self.request | {"available_hours": hours}
                model = run({"request": request}, {})["result"]
                self.assertTrue(check({"request": request, "result": model}, {}))
                candidate = solve({"request": model}, {})["result"]
                self.assertEqual(candidate["point"], {"make": make, "buy": buy})
                proof = prove({"request": model, "candidate": candidate}, {})["result"]
                for field in (
                    "feasible",
                    "integer_cost",
                    "cost",
                    "lower_bound",
                    "optimal",
                ):
                    self.assertEqual(proof[field]["verdict"], "pass")
                self.assertEqual(proof["cost"]["value"], make + 2 * buy)
                self.assertEqual(proof["lower_bound"]["value"], bound)
                self.assertEqual(proof["optimal"]["basis"], basis)

    def test_cases_pin_the_domain_not_the_solver_answer(self):
        for case in json.loads(
            (Path(__file__).resolve().parents[1] / "cases.json").read_bytes()
        ):
            inputs = {"request": case["request"]}
            outputs = inputs | run(inputs, {})
            params = {
                "scope": "factory-batch-model",
                "reference": case["expected"],
                "inputs": inputs,
            }
            self.assertTrue(compare(outputs, params))
            outputs["result"]["constraints"]["labour"]["rhs"] += 1
            self.assertFalse(check(outputs, {}))
            self.assertFalse(compare(outputs, params))

    def test_mistyped_or_unmodelled_orders_are_rejected(self):
        for patch in (
            {"order_batches": True},
            {"order_batches": 1.5},
            {"order_batches": 0},
            {"available_hours": -1},
            {"available_hours": 1.25},
            {"overtime": 3},
        ):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                run({"request": self.request | patch}, {})

    def test_domain_checker_rejects_corrupted_units_columns_and_relations(self):
        for path, value in [
            (("objective", "terms", "make"), True),
            (("constraints", "labour", "terms", "buy"), 1),
            (("constraints", "order", "sense"), ">="),
            (("variables", "make", "unit"), "h"),
            (("constraints", "labour", "unit"), "min"),
        ]:
            with self.subTest(path=path):
                inputs = {"request": self.request}
                result = run(inputs, {})["result"]
                node = result
                for k in path[:-1]:
                    node = node[k]
                node[path[-1]] = value
                self.assertFalse(check(inputs | {"result": result}, {}))

    def test_half_batches_are_not_deliveries(self):
        model = run({"request": self.request}, {})["result"]
        witness = {
            "point": {"make": "3/2", "buy": "1/2"},
            "cost": "5/2",
            "dual": {"order": 2, "labour": "-1/2"},
        }
        proof = method("finite-linear-proof")(
            {"request": model, "candidate": witness}, {}
        )["result"]
        self.assertEqual(proof["lower_bound"], {"verdict": "pass", "value": "5/2"})
        self.assertEqual(proof["feasible"]["violations"], ["domain:buy", "domain:make"])
        self.assertEqual(proof["optimal"]["verdict"], "fail")
        model["variables"]["buy"]["domain"] = "continuous"
        self.assertFalse(check({"request": self.request, "result": model}, {}))
