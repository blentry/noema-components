import json
from pathlib import Path
import runpy
import unittest


HERE = Path(__file__).resolve().parent
CASES = json.loads((HERE / "cases.json").read_bytes())
generate = runpy.run_path(str(HERE / "run.py"))["run"]
check = runpy.run_path(str(HERE / "check.py"))["check"]
compare = runpy.run_path(str(HERE / "oracle.py"))["check"]
Balance = runpy.run_path(str(HERE / "resources/balance.py"))["Balance"]


class LongitudinalBalanceTests(unittest.TestCase):
    def test_bound_source_must_contain_the_same_model_solver_and_license(self):
        inputs = {"request": CASES[0]["request"]}
        output = generate(inputs, {})
        model = output["result"]
        files = model["source"]["files"]
        self.assertEqual(json.loads(files["model.json"]), {k: v for k, v in model.items() if k != "source"})
        self.assertEqual(files["balance.py"].encode(), (HERE / "resources/balance.py").read_bytes())
        self.assertEqual(files["LICENSE"].encode(), (HERE / "LICENSE").read_bytes())
        for key in ("balance.py", "__main__.py", "model.json", "LICENSE"):
            with self.subTest(key=key):
                original = files[key]
                files[key] = "wrong"
                self.assertFalse(check(output, {"inputs": inputs}))
                files[key] = original

    def test_fixed_models_and_independent_checks(self):
        for case in CASES:
            with self.subTest(case=case["id"]):
                inputs = {"request": case["request"]}
                outputs = generate(inputs, {})
                params = {"inputs": inputs, "reference": case["expected"]}
                self.assertTrue(check(outputs, params))
                self.assertTrue(compare(outputs, params))
                wrong = dict(case["expected"], weight_N=0)
                self.assertFalse(compare(outputs, dict(params, reference=wrong)))
                outputs["result"]["variables"]["G"]["value"] *= 1.1
                self.assertFalse(check(outputs, params))
                self.assertFalse(compare(outputs, params))

    def test_serialized_model_is_sufficient_for_an_independent_consumer(self):
        for case in CASES:
            with self.subTest(case=case["id"]):
                model = generate({"request": case["request"]}, {})["result"]
                balance = Balance(json.loads(json.dumps(model, allow_nan=False)))
                probe = case["expected"]["probe"]
                acceleration = probe["acceleration_mps2"]
                resistance, projection = probe["resistance_N"], probe["projection"]
                force = balance.wheel_force(acceleration, resistance, projection)
                self.assertAlmostEqual(force, case["expected"]["wheel_force_N"])
                self.assertAlmostEqual(balance.acceleration(force, resistance, projection), acceleration)
                signed, positive = balance.wheel_work(force, probe["distance_m"])
                self.assertAlmostEqual(signed, force * probe["distance_m"])
                self.assertAlmostEqual(positive, case["expected"]["positive_work_J"])
                self.assertEqual(balance.wheel_work(force, 0), (0, 0))

    def test_rotation_changes_inertia_but_not_static_load(self):
        def instance(rotating):
            inputs = {"request": {"mass_kg": 1000, "rotating_mass_kg": rotating}}
            return Balance(generate(inputs, {})["result"])

        light, heavy = instance(0), instance(100)
        self.assertEqual(light.weight_N, heavy.weight_N)
        self.assertEqual(light.wheel_force(0, 100, -0.1), heavy.wheel_force(0, 100, -0.1))
        self.assertAlmostEqual(heavy.wheel_force(2, 100, -0.1) - light.wheel_force(2, 100, -0.1), 200)

    def test_invalid_masses(self):
        with self.assertRaises(ValueError):
            generate({"request": dict(CASES[0]["request"], mass_flow_kg_s=4)}, {})
        for mass, rotation in [(0, 0), (100, -1), (True, 0), (1, "2"), (1, float("nan")), (1e308, 1)]:
            with self.subTest(mass=mass, rotation=rotation), self.assertRaises(ValueError):
                generate({"request": {"mass_kg": mass, "rotating_mass_kg": rotation}}, {})


if __name__ == "__main__":
    unittest.main()
