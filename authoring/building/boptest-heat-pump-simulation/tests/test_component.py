import importlib.util
import json
import unittest
from pathlib import Path


COMPONENT = Path(__file__).resolve().parents[1]


def load_module(name):
    spec = importlib.util.spec_from_file_location(name, COMPONENT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class BoptestSimulationCases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.run_module = load_module("run")
        cls.check_module = load_module("check")
        cls.oracle_module = load_module("oracle")
        cls.cases = json.loads((COMPONENT / "cases.json").read_text())

    def test_official_reference_case(self):
        for case in self.cases:
            with self.subTest(case=case["id"]):
                output = self.run_module.run({"request": case["request"]}, {})
                envelope = {"request": case["request"], "result": output["result"]}
                self.assertTrue(self.check_module.check(envelope, {}))
                self.assertTrue(self.oracle_module.check(envelope, {
                    "reference": case["expected"],
                    "inputs": {"request": case["request"]},
                    "scope": "BOPTEST BESTEST hydronic heat-pump initialize reference checkpoints",
                    "atol": case["atol"],
                    "rtol": case["rtol"],
                }))

    def test_policy_output_is_accepted_by_simulator(self):
        policy_dir = COMPONENT.parent / "heat-pump-control-policy"
        policy_spec = importlib.util.spec_from_file_location("policy_run", policy_dir / "run.py")
        policy = importlib.util.module_from_spec(policy_spec)
        policy_spec.loader.exec_module(policy)
        policy_output = policy.run({"request": {"samples": [
            {"time_s": 0, "predicted_zone_temperature_c": 18.0, "occupied": True},
            {"time_s": 30, "predicted_zone_temperature_c": 19.5, "occupied": True},
            {"time_s": 60, "predicted_zone_temperature_c": 20.2, "occupied": True},
        ]}}, {})
        request = {
            "start_time_s": 0,
            "duration_s": 60,
            "step_s": 30,
            "strategy_result": policy_output["result"],
        }
        output = self.run_module.run({"request": request}, {})
        self.assertTrue(self.check_module.check({
            "request": request,
            "result": output["result"],
        }, {}))

    def test_checker_rejects_energy_imbalance(self):
        case = self.cases[0]
        output = self.run_module.run({"request": case["request"]}, {})
        envelope = {"request": case["request"], "result": output["result"]}
        envelope["result"]["series"][0]["condenser_heat_w"] += 100.0
        self.assertFalse(self.check_module.check(envelope, {}))


if __name__ == "__main__":
    unittest.main()
