import importlib.util
from hashlib import sha256
import json
import unittest
from pathlib import Path


COMPONENT = Path(__file__).resolve().parents[1]


def load_module(name):
    spec = importlib.util.spec_from_file_location(name, COMPONENT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PolicyCases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.run_module = load_module("run")
        cls.check_module = load_module("check")
        cls.oracle_module = load_module("oracle")
        cls.cases = json.loads((COMPONENT / "cases.json").read_text())

    def test_cases_and_independent_references(self):
        for case in self.cases:
            with self.subTest(case=case["id"]):
                output = self.run_module.run({"request": case["request"]}, {})
                envelope = {"request": case["request"], "result": output["result"]}
                self.assertTrue(self.check_module.check(envelope, {}))
                self.assertTrue(self.oracle_module.check(envelope, {
                    "reference": case["expected"],
                    "inputs": {"request": case["request"]},
                    "scope": "proportional heating schedule and BOPTEST command conversion",
                }))

    def test_checker_rejects_changed_compressor_command(self):
        case = self.cases[0]
        output = self.run_module.run({"request": case["request"]}, {})
        envelope = {"request": case["request"], "result": output["result"]}
        envelope["result"]["schedule"][0]["controls"]["oveHeaPumY_u"] = 0.1
        self.assertFalse(self.check_module.check(envelope, {}))

    def test_exported_strategy_identifies_the_executable_bytes(self):
        request = self.cases[0]["request"]
        output = self.run_module.run({"request": request}, {})
        policy = output["result"]["policy"]
        self.assertEqual(policy["digest"], "sha256:" + sha256((COMPONENT / "run.py").read_bytes()).hexdigest())
        policy["digest"] = "sha256:" + "0" * 64
        self.assertFalse(self.check_module.check({**output, "request": request}, {}))


if __name__ == "__main__":
    unittest.main()
