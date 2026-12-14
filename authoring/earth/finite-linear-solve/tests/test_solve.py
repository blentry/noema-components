"""Tests of the common model material and optimizer-to-verifier boundary."""

import unittest

from check import check
from linear_model import program, row, variable
from run import run


class SolveTests(unittest.TestCase):
    def solve(self, domain="integer", rhs=3, upper=4):
        model = program(
            {"x": variable(0, upper, "1", domain)},
            {"minimum": row({"x": 2}, ">=", rhs, "1")},
            {"x": 1},
            unit="credit",
        )
        inputs = {"request": model}
        result = run(inputs, {})
        self.assertTrue(check(inputs | result, {}))
        return result["result"]

    def test_relaxation_and_integer_witness_differ(self):
        integer = self.solve()
        self.assertEqual(integer["point"], {"x": 2})
        self.assertEqual(integer["dual"], {"minimum": "1/2"})
        self.assertEqual(self.solve("continuous")["point"], {"x": "3/2"})

    def test_no_candidate_is_not_proof_of_infeasibility(self):
        self.assertIsNone(self.solve(rhs=9)["point"])

    def test_inverted_bounds_and_empty_units_rejected(self):
        with self.assertRaises(ValueError):
            self.solve(upper=-1)
        with self.assertRaises(ValueError):
            program({"x": variable(0, 2, "")}, {}, {"x": 1}, unit="credit")
