"""Break the delivered model or its implementation in isolation from the author tree."""

import json
import runpy
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
CONSUMERS = ("car-cycle-energy", "railway-running-time")
generate = runpy.run_path(str(HERE / "run.py"))["run"]


def _stage(root, name):
    source = HERE.parent / name
    target = root / name
    target.mkdir()
    shutil.copyfile(source / "run.py", target / "run.py")
    if name == "car-cycle-energy":
        shutil.copytree(source / "resources", target / "resources")
    return target / "run.py"


class ConsumerTests(unittest.TestCase):
    def test_export_is_required_by_both_consumers(self):
        with TemporaryDirectory() as directory:
            for name in CONSUMERS:
                with self.subTest(component=name):
                    entry = _stage(Path(directory), name)
                    with self.assertRaisesRegex(FileNotFoundError, "balance.py"):
                        runpy.run_path(str(entry))

    def test_missing_or_incompatible_delivery(self):
        for name in CONSUMERS:
            folder = HERE.parent / name
            solve = runpy.run_path(str(folder / "run.py"))["run"]
            prepare = runpy.run_path(str(folder / "prepare.py"))["run"]
            request = json.loads((folder / "cases.json").read_bytes())[-1]["request"]
            inputs = {"request": request}
            masses = prepare(inputs, {})
            with self.subTest(component=name, missing="balance"), self.assertRaises(ValueError):
                solve(inputs, {})
            for relation in ("force_balance", "positive_work"):
                with self.subTest(component=name, missing=relation), self.assertRaises(ValueError):
                    model = generate(masses, {})["result"]
                    del model["relations"][relation]
                    solve(dict(inputs, balance=model), {})
            with self.subTest(component=name, unit="kN"), self.assertRaises(ValueError):
                model = generate(masses, {})["result"]
                model["variables"]["G"]["unit"] = "kN"
                solve(dict(inputs, balance=model), {})
            with self.subTest(component=name, wrong="mass"), self.assertRaises(ValueError):
                masses["request"]["mass_kg"] += 1
                solve(dict(inputs, balance=generate(masses, {})["result"]), {})

    def test_independent_checks_catch_changed_coefficients_and_implementation(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            exported = root / HERE.name / "resources"
            exported.mkdir(parents=True)
            shutil.copyfile(HERE / "resources/balance.py", exported / "balance.py")
            for name in CONSUMERS:
                folder = HERE.parent / name
                module = runpy.run_path(str(_stage(root, name)))
                prepare = runpy.run_path(str(folder / "prepare.py"))["run"]
                check = runpy.run_path(str(folder / "check.py"))["check"]
                oracle = runpy.run_path(str(folder / "oracle.py"))["check"]
                case = json.loads((folder / "cases.json").read_bytes())[-1]
                params = {"inputs": {"request": case["request"]}, "reference": case["expected"]}
                model = generate(prepare(params["inputs"], {}), {})["result"]
                inputs = dict(params["inputs"], balance=model)
                solve = module["run"]
                baseline = solve(inputs, {})
                self.assertTrue(check(baseline, params))
                self.assertTrue(oracle(baseline, params))

                # A changed coefficient reaches the numerical solver even with unchanged input masses.
                with patch.dict(model["variables"]["M"], value=model["variables"]["M"]["value"] * 1.1):
                    altered_model = solve(inputs, {})
                with patch.object(module["Balance"], "_load", return_value=0.0):
                    ignored_resistance = solve(inputs, {})
                with patch.object(module["Balance"], "wheel_work", side_effect=lambda f, dx: (f * dx, 0.0)):
                    lost_work = solve(inputs, {})
                for error, outputs in (("inertia", altered_model), ("load", ignored_resistance), ("work", lost_work)):
                    with self.subTest(component=name, error=error):
                        self.assertNotEqual(outputs, baseline)
                        self.assertFalse(check(outputs, params))
                        self.assertFalse(oracle(outputs, params))


if __name__ == "__main__":
    unittest.main()
