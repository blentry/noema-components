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


class CarCycleEnergyTests(unittest.TestCase):
    def test_checker_accepts_the_normal_component_input_binding(self):
        case = CASES[0]
        request = case["request"]
        result = runner.run({"request": request}, {})["result"]
        self.assertTrue(checker.check({"request": request, "result": result}, {}))

    def test_public_cycle_cases_and_independent_reference(self):
        for case in CASES:
            with self.subTest(case=case["id"]):
                request = case["request"]
                result = runner.run({"request": request}, {})["result"]
                outputs = {"request": request, "result": result}
                parameters = {
                    "inputs": {"request": request},
                    "reference": case["expected"],
                    "scope": "EPA UDDS model-energy calculation",
                    "atol": case["atol"],
                    "rtol": case["rtol"],
                }
                self.assertTrue(result["cycle_feasible"])
                self.assertTrue(checker.check(outputs, parameters))
                self.assertTrue(oracle.check(outputs, parameters))

    def test_reports_power_infeasibility(self):
        request = dict(CASES[0]["request"])
        request["vehicle"] = dict(request["vehicle"], max_drive_power_W=1000)
        result = runner.run({"request": request}, {})["result"]
        self.assertFalse(result["cycle_feasible"])
        self.assertIn("maximum drive power exceeded", result["feasibility_violations"])

    def test_checker_rejects_bad_energy_balance(self):
        case = CASES[0]
        request = case["request"]
        result = runner.run({"request": request}, {})["result"]
        result["net_battery_energy_Wh"] += 1
        self.assertFalse(checker.check(
            {"request": request, "result": result},
            {"inputs": {"request": request}},
        ))

    def test_rejects_an_unknown_cycle_identifier(self):
        request = dict(CASES[0]["request"], cycle_id="not-a-cycle")
        with self.assertRaises(ValueError):
            runner.run({"request": request}, {})


if __name__ == "__main__":
    unittest.main()
