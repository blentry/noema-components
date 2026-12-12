import importlib.util
import json
import pathlib
import unittest


HERE = pathlib.Path(__file__).parent


def _load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


runner = _load("run")
checker = _load("check")
oracle = _load("oracle")
CASES = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))


class ShipHydrostaticsTests(unittest.TestCase):
    def test_public_series60_loading_cases(self):
        for case in CASES:
            with self.subTest(case=case["id"]):
                request = case["request"]
                result = runner.run({"request": request}, {})["result"]
                outputs = {"request": request, "result": result}
                parameters = {
                    "inputs": {"request": request},
                    "reference": case["expected"],
                    "scope": "upright static Series 60 parent offsets",
                    "atol": case["atol"],
                    "rtol": case["rtol"],
                }
                self.assertTrue(checker.check(outputs, parameters))
                self.assertTrue(oracle.check(outputs, parameters))

    def test_checker_rejects_displacement_imbalance(self):
        case = CASES[0]
        request = case["request"]
        result = runner.run({"request": request}, {})["result"]
        result["mass_balance_residual_kg"] = 5000
        self.assertFalse(checker.check(
            {"request": request, "result": result},
            {"inputs": {"request": request}},
        ))

    def test_oracle_rejects_wrong_draft_reference(self):
        case = CASES[0]
        request = case["request"]
        result = runner.run({"request": request}, {})["result"]
        reference = dict(case["expected"], draft_m=9)
        self.assertFalse(oracle.check(
            {"request": request, "result": result},
            {"inputs": {"request": request}, "reference": reference},
        ))

    def test_rejects_load_above_offset_range(self):
        request = dict(CASES[1]["request"], displacement_mass_kg=1e9)
        with self.assertRaises(ValueError):
            runner.run({"request": request}, {})


if __name__ == "__main__":
    unittest.main()
