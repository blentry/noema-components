"""Adversarial witnesses, independent of any optimizer installation."""

import unittest
from copy import deepcopy

from check import check
from run import run


class ProofTests(unittest.TestCase):
    def setUp(self):
        self.model = {
            "variables": {
                "x": {"lower": 0, "upper": 4, "domain": "integer", "unit": "1"}
            },
            "constraints": {
                "floor": {"terms": {"x": 2}, "sense": ">=", "rhs": 3, "unit": "1"}
            },
            "objective": {"terms": {"x": 1}, "offset": 0, "unit": "credit"},
        }
        self.candidate = {"point": {"x": 2}, "cost": 2, "dual": {"floor": "1/2"}}

    def prove(self, **changes):
        inputs = {"request": self.model, "candidate": self.candidate | changes}
        outputs = run(inputs, {})
        self.assertTrue(check(inputs | outputs, {}))
        return outputs["result"]

    def test_ceiling_requires_integer_objective(self):
        proof = self.prove()
        self.assertEqual(proof["lower_bound"]["value"], "3/2")
        self.assertEqual(proof["optimal"]["verdict"], "pass")
        self.model["variables"]["x"]["domain"] = "continuous"
        self.assertEqual(self.prove()["optimal"]["verdict"], "unknown")
        self.assertEqual(
            self.prove(alternative={"x": "3/2"})["optimal"]["verdict"], "fail"
        )

    def test_feasibility_and_cost_alone_leave_optimality_open(self):
        del self.candidate["dual"]
        proof = self.prove()
        self.assertEqual(
            [proof[k]["verdict"] for k in ("feasible", "cost", "optimal")],
            ["pass", "pass", "unknown"],
        )

    def test_wrong_sign_wrong_cost_and_infeasible_witness(self):
        self.assertEqual(
            self.prove(dual={"floor": -1})["lower_bound"]["verdict"], "fail"
        )
        self.assertEqual(
            self.prove(dual={"floor": -1})["optimal"]["verdict"], "unknown"
        )
        self.assertEqual(self.prove(cost=1)["cost"]["verdict"], "fail")
        self.assertNotEqual(self.prove(cost=1)["optimal"]["verdict"], "pass")
        self.assertEqual(self.prove(point={"x": 1.5})["feasible"]["verdict"], "fail")
        self.assertEqual(self.prove(point={"x": 1})["feasible"]["verdict"], "fail")

    def test_nonintegral_offset_does_not_round_up(self):
        self.model["objective"]["offset"] = 0.5
        proof = self.prove(cost="5/2")
        self.assertEqual(proof["integer_cost"]["verdict"], "unknown")
        self.assertEqual(proof["optimal"]["verdict"], "unknown")

    def test_no_solver_assertion_or_incomplete_solution_as_evidence(self):
        self.candidate = {"point": None, "cost": None, "dual": None}
        result = self.prove()
        self.assertTrue(
            all(
                r["verdict"] == "unknown"
                for r in (result["optimal"], result["feasible"], result["cost"])
            )
        )

    def test_corrupted_proof(self):
        original = self.prove()
        for field in ("lower_bound", "optimal", "cost", "feasible", "integer_cost"):
            proof = deepcopy(original)
            proof[field]["verdict"] = "fail"
            self.assertFalse(
                check(
                    {
                        "request": self.model,
                        "candidate": self.candidate,
                        "result": proof,
                    },
                    {},
                )
            )

    def test_boolean_dimension_and_unknown_terms_rejected(self):
        for bad in (True, float("nan"), "1/0"):
            with self.assertRaises(ValueError):
                self.prove(point={"x": bad})
        self.model["constraints"]["floor"]["terms"]["z"] = 1
        with self.assertRaises(ValueError):
            self.prove()
