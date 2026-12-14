"""Exercise the deployed causal interface and both Riccati certificates."""

import json
from pathlib import Path
import runpy
import unittest


ROOT = Path(__file__).resolve().parent
design = runpy.run_path(str(ROOT / "run.py"))["design"]
verify = runpy.run_path(str(ROOT / "check.py"))["check"]


class DesignTests(unittest.TestCase):
    def setUp(self):
        self.request = json.loads((ROOT / "cases.json").read_bytes())[1]["request"]
        self.result = design(self.request)

    def valid(self):
        return verify({"result": self.result}, {"inputs": {"request": self.request}})

    def test_deployment(self):
        self.assertTrue(self.valid())
        program = {}
        exec(self.result["program"], program)
        start, step = program["init"], program["step"]
        self.assertEqual(start(), (0.0, 0.0))
        z, u = step(start(), 0.0, 1, 0)
        self.assertEqual(u, self.request["limit"])
        self.assertEqual(step(start(), 1000.0, 1, 0), (z, u))
        self.assertEqual(step(start(), 0.0, -1, 0)[1], -u)
        with self.assertRaises(TypeError):
            step(start(), 0, 0.1, 0, 0)
        with self.assertRaises(ValueError):
            step(start(), 0, 0.1, float("nan"))

    def test_certificate_substitution(self):
        for key in ("P", "S", "F"):
            with self.subTest(key=key):
                self.result = design(self.request)
                self.result["certificate"][key][0][0] += 5.0
                self.assertFalse(self.valid())

    def test_equilibrium_substitution(self):
        self.result["certificate"]["equilibrium"][0] = -1
        self.assertFalse(self.valid())

    def test_program_substitution(self):
        self.result["program"] += "\nLAW['limit'] = 1000\n"
        self.assertFalse(self.valid())

    def test_refuse_bad_weights_or_period(self):
        for field, bad in (("w", [0]), ("q", [0, 0]), ("dt_s", -0.1), ("limit", 0)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                design({**self.request, field: bad})
