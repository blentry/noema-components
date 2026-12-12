import importlib.util
import json
import sys
import unittest
from pathlib import Path


COMPONENT = Path(__file__).resolve().parents[1]


def load_module(name):
    spec = importlib.util.spec_from_file_location(name, COMPONENT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class EpanetNet1Cases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.run_module = load_module("run")
        cls.check_module = load_module("check")
        cls.oracle_module = load_module("oracle")
        cls.case = json.loads((COMPONENT / "cases.json").read_text())[0]

    def test_daily_simulation_matches_official_reference(self):
        request = self.case["request"]
        output = self.run_module.run({"request": request}, {})
        envelope = {"request": request, "result": output["result"]}
        self.assertEqual(len(output["result"]["series"]), 25)
        self.assertTrue(self.check_module.check(envelope, {}))
        self.assertTrue(self.oracle_module.check(envelope, {
            "reference": self.case["expected"],
            "inputs": {"request": request},
            "scope": "EPANET official Net1 binary result checkpoints",
            "atol": self.case["atol"],
            "rtol": self.case["rtol"],
        }))

    def test_checker_rejects_changed_pipe_flow(self):
        request = {"duration_s": 3600}
        output = self.run_module.run({"request": request}, {})
        envelope = {"request": request, "result": output["result"]}
        envelope["result"]["series"][0]["links"]["10"]["flow_m3_s"] += 0.01
        self.assertFalse(self.check_module.check(envelope, {}))

    def test_partial_day_has_hourly_reports(self):
        request = {"duration_s": 21600}
        output = self.run_module.run({"request": request}, {})
        envelope = {"request": request, "result": output["result"]}
        self.assertEqual(len(output["result"]["series"]), 7)
        self.assertTrue(self.check_module.check(envelope, {}))


if __name__ == "__main__":
    unittest.main()
