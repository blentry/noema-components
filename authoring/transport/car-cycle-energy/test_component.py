import importlib.util
import json
import pathlib
import runpy
import unittest


HERE = pathlib.Path(__file__).parent


def _load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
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


class CarCycleEnergyTests(unittest.TestCase):
    def test_checker_accepts_the_normal_component_input_binding(self):
        case = CASES[0]
        request = case["request"]
        result = _solve(request)
        self.assertTrue(checker.check({"request": request, "result": result}, {}))

    def test_public_cycle_cases_and_independent_reference(self):
        for case in CASES:
            with self.subTest(case=case["id"]):
                request = case["request"]
                result = _solve(request)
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
        result = _solve(request)
        self.assertFalse(result["cycle_feasible"])
        self.assertIn("maximum drive power exceeded", result["feasibility_violations"])

    def test_checker_rejects_bad_energy_balance(self):
        case = CASES[0]
        request = case["request"]
        result = _solve(request)
        result["net_battery_energy_Wh"] += 1
        self.assertFalse(checker.check(
            {"request": request, "result": result},
            {"inputs": {"request": request}},
        ))

    def test_rejects_an_unknown_cycle_identifier(self):
        request = dict(CASES[0]["request"], cycle_id="not-a-cycle")
        with self.assertRaises(ValueError):
            _solve(request)

    def test_fixed_speed_trace_does_not_fix_wheel_work(self):
        baseline = CASES[0]["request"]
        request = dict(baseline, vehicle=dict(baseline["vehicle"], rolling_resistance_coefficient=0.02))
        light, resistive = _solve(baseline), _solve(request)
        self.assertEqual(light["cycle_sha256"], resistive["cycle_sha256"])
        self.assertEqual(light["distance_km"], resistive["distance_km"])
        field = "wheel_positive_traction_energy_Wh"
        self.assertGreater(resistive[field], light[field])
        resistive[field] = light[field]
        self.assertFalse(checker.check({"request": request, "result": resistive}, {}))

    def test_battery_conversion_is_outside_wheel_balance(self):
        baseline = CASES[0]["request"]
        request = dict(baseline, vehicle=dict(baseline["vehicle"], drive_efficiency=0.75, max_regen_power_W=0))
        original, changed = _solve(baseline), _solve(request)
        wheel = original["wheel_positive_traction_energy_Wh"]
        self.assertEqual(changed["wheel_positive_traction_energy_Wh"], wheel)
        self.assertAlmostEqual(changed["battery_traction_energy_Wh"], wheel / 0.75)
        self.assertEqual(changed["battery_regeneration_energy_Wh"], 0)
        self.assertGreater(changed["net_battery_energy_Wh"], original["net_battery_energy_Wh"])
        self.assertTrue(checker.check({"request": request, "result": changed}, {}))


if __name__ == "__main__":
    unittest.main()
