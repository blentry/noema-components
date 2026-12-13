import importlib.util
import json
import pathlib
import runpy
import unittest


HERE = pathlib.Path(__file__).parent


def _load(module_name):
    spec = importlib.util.spec_from_file_location(module_name, HERE / f"{module_name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


runner = _load("run")
prepare = _load("prepare")
generate = runpy.run_path(str(HERE.parent / "longitudinal-balance/run.py"))["run"]
checker = _load("check")
oracle = _load("oracle")
CASES = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))


def _solve(request):
    inputs = {"request": request}
    inputs["balance"] = generate(prepare.run(inputs, {}), {})["result"]
    return runner.run(inputs, {})["result"]


class RailwayRunningTimeTests(unittest.TestCase):
    def test_analytical_cases(self):
        for case in CASES:
            with self.subTest(case=case["id"]):
                request = case["request"]
                result = _solve(request)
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
        result = _solve(request)
        result["speed_profile"][20]["speed_mps"] = 25
        outputs = {"request": request, "result": result}
        parameters = {"inputs": {"request": request}, "reference": case["expected"]}
        self.assertFalse(checker.check(outputs, parameters))

    def test_oracle_rejects_changed_reference(self):
        case = CASES[0]
        request = case["request"]
        result = _solve(request)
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
        result = _solve(request)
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
            _solve(request)

    def test_same_speed_profile_different_positive_work(self):
        free, loaded = (_solve(case["request"]) for case in CASES[1:3])
        self.assertEqual(free["speed_profile"], loaded["speed_profile"])
        self.assertEqual(free["running_time_s"], loaded["running_time_s"])
        field = "wheel_traction_energy_Wh"
        # The additional 20 kN acts over 100 m of acceleration and 1800 m of cruise.
        self.assertAlmostEqual(loaded[field] - free[field], 20000 * 1900 / 3600)
        loaded[field] = loaded["section_results"][0][field] = free[field]
        params = {"inputs": {"request": CASES[2]["request"]}, "reference": CASES[2]["expected"]}
        self.assertFalse(checker.check({"result": loaded}, params))
        self.assertFalse(oracle.check({"result": loaded}, params))

    def test_rotation_affects_acceleration_not_grade_load(self):
        base = CASES[1]["request"]
        grade_load = 200000 * 9.80665 * 0.01
        train = dict(base["train"], rotating_mass_kg=20000,
                     max_tractive_effort_N=440000 + grade_load, max_brake_force_N=440000 - grade_load)
        request = dict(base, train=train, route=[dict(base["route"][0], grade=0.01)])
        result = _solve(request)
        reference = dict(CASES[1]["expected"], wheel_traction_energy_Wh=(440000 * 100 + grade_load * 1900) / 3600)
        params = {"inputs": {"request": request}, "reference": reference}
        self.assertTrue(checker.check({"result": result}, params))
        self.assertTrue(oracle.check({"result": result}, params))


if __name__ == "__main__":
    unittest.main()
