import importlib.util
import json
import pathlib
import unittest


HERE = pathlib.Path(__file__).parent


def _load(module_name):
    spec = importlib.util.spec_from_file_location(module_name, HERE / f"{module_name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


runner = _load("run")
checker = _load("check")
oracle = _load("oracle")
CASES = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))


class RailwayRunningTimeTests(unittest.TestCase):
    def test_analytical_cases(self):
        for case in CASES:
            with self.subTest(case=case["id"]):
                request = case["request"]
                result = runner.run({"request": request}, {})["result"]
                outputs = {"request": request, "result": result}
                parameters = {
                    "inputs": {"request": request},
                    "reference": case["expected"],
                    "scope": "uniform single-section analytical qualification",
                    "atol": case.get("atol", 1e-5),
                    "rtol": case.get("rtol", 1e-7),
                }
                self.assertTrue(checker.check(outputs, parameters))
                self.assertTrue(oracle.check(outputs, parameters))

    def test_checker_rejects_speed_limit_violation(self):
        case = CASES[1]
        request = case["request"]
        result = runner.run({"request": request}, {})["result"]
        result["speed_profile"][20]["speed_mps"] = 25
        outputs = {"request": request, "result": result}
        parameters = {"inputs": {"request": request}, "reference": case["expected"]}
        self.assertFalse(checker.check(outputs, parameters))

    def test_oracle_rejects_changed_reference(self):
        case = CASES[0]
        request = case["request"]
        result = runner.run({"request": request}, {})["result"]
        wrong_reference = dict(case["expected"], running_time_s=50)
        parameters = {"inputs": {"request": request}, "reference": wrong_reference}
        self.assertFalse(oracle.check({"request": request, "result": result}, parameters))

    def test_intermediate_speed_restriction_runs(self):
        case = CASES[0]["request"]
        request = dict(case)
        request["route"] = [
            {"id": "approach", "length_m": 1000, "grade": 0, "speed_limit_mps": 60},
            {"id": "slow-zone", "length_m": 200, "grade": 0, "speed_limit_mps": 15},
            {"id": "departure", "length_m": 1000, "grade": 0, "speed_limit_mps": 60},
        ]
        result = runner.run({"request": request}, {})["result"]
        outputs = {"request": request, "result": result}
        self.assertTrue(checker.check(outputs, {"inputs": {"request": request}}))
        self.assertAlmostEqual(result["speed_profile"][200]["speed_mps"], 15.0)
        self.assertAlmostEqual(result["speed_profile"][-1]["speed_mps"], 0.0)

    def test_rejects_unreachable_route(self):
        request = dict(CASES[0]["request"])
        request["train"] = dict(request["train"])
        request["train"]["max_tractive_effort_N"] = 1000
        request["route"] = [dict(request["route"][0], grade=0.1)]
        with self.assertRaises(ValueError):
            runner.run({"request": request}, {})


if __name__ == "__main__":
    unittest.main()
