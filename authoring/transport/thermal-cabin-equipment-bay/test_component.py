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


class ThermalBalanceTests(unittest.TestCase):
    def test_cabin_and_spacecraft_reference_cases(self):
        for case in CASES:
            with self.subTest(case=case["id"]):
                request = case["request"]
                result = runner.run({"request": request}, {})["result"]
                outputs = {"request": request, "result": result}
                parameters = {
                    "inputs": {"request": request},
                    "reference": case["expected"],
                    "scope": "single-node midpoint thermal model",
                    "atol": case["atol"],
                    "rtol": case["rtol"],
                }
                self.assertTrue(checker.check(outputs, parameters))
                self.assertTrue(oracle.check(outputs, parameters))

    def test_checker_rejects_broken_energy_closure(self):
        case = CASES[1]
        request = case["request"]
        result = runner.run({"request": request}, {})["result"]
        result["step_results"][0]["radiation_J"] += 1000
        self.assertFalse(checker.check(
            {"request": request, "result": result},
            {"inputs": {"request": request}},
        ))

    def test_rejects_nonpositive_absolute_temperature(self):
        request = dict(CASES[0]["request"], initial_temperature_K=0)
        with self.assertRaises(ValueError):
            runner.run({"request": request}, {})

    def test_rejects_emissivity_outside_unit_interval(self):
        request = dict(CASES[1]["request"])
        request["time_steps"] = [dict(CASES[1]["request"]["time_steps"][0], emissivity=1.1)]
        with self.assertRaises(ValueError):
            runner.run({"request": request}, {})


if __name__ == "__main__":
    unittest.main()
