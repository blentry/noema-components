import base64
import json
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory
import unittest


HERE = Path(__file__).resolve().parent


class ProductTests(unittest.TestCase):
    def setUp(self):
        self.build = runpy.run_path(str(HERE / "run.py"))["run"]
        self.check = runpy.run_path(str(HERE / "check.py"))["check"]
        self.source = runpy.run_path(str(HERE.parents[1] / "transport/longitudinal-balance/run.py"))[
            "run"
        ]({"request": {"mass_kg": 1000, "rotating_mass_kg": 100}}, {})["result"]["source"]
        self.inputs = {
            "source": self.source,
            "request": {
                "filename": "fixed.pyz",
                "probe": {"acceleration_mps2": 1, "resistance_N": 50, "projection": 0.01, "distance_m": 10},
            },
        }

    def test_changed_or_missing_resources_fail_before_execution(self):
        for name in ("balance.py", "model.json", "LICENSE", "__main__.py"):
            with self.subTest(name=name):
                original = self.source["files"].pop(name)
                with self.assertRaises(ValueError):
                    self.build(self.inputs, {})
                self.source["files"][name] = original + "changed"
                with self.assertRaises(ValueError):
                    self.build(self.inputs, {})
                self.source["files"][name] = original

    def test_process_uses_composed_solver_and_a_new_braking_input(self):
        product = self.build(self.inputs, {})["result"]
        self.assertEqual(product, self.build(self.inputs, {})["result"])
        self.assertAlmostEqual(product["observed"]["positive_work_J"], 12480.665)
        output = {**self.inputs, "result": product}
        self.assertTrue(self.check(output, {"inputs": self.inputs}))
        with TemporaryDirectory() as empty:
            path = Path(empty) / product["filename"]
            path.write_bytes(base64.b64decode(product["archive_base64"], validate=True))
            trial = subprocess.run(
                ["/usr/bin/python3", "-I", "-S", "-B", path], cwd=empty, env={}, check=True,
                input=json.dumps({"wheel_force_N": -1050, "resistance_N": 50, "projection": 0, "distance_m": 5}),
                text=True, capture_output=True, timeout=10,
            )
            result = json.loads(trial.stdout)
            self.assertEqual(result["acceleration_mps2"], -1)
            self.assertEqual((result["work_J"], result["positive_work_J"]), (-5250, 0))
            self.assertEqual(result["used"]["balance.py"], self.source["digests"]["balance.py"])
        product["observed"]["positive_work_J"] = 0
        self.assertFalse(self.check(output, {"inputs": self.inputs}))
