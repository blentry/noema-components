import importlib.util
import copy
import json
import os
import sys
import unittest
from pathlib import Path

COMPONENT = Path(__file__).resolve().parents[1]
EXECUTABLE = os.environ.get("ENERGYPLUS_88_EXECUTABLE")


def load(name):
    spec = importlib.util.spec_from_file_location(f"bestest_{name}", COMPONENT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@unittest.skipUnless(EXECUTABLE, "set ENERGYPLUS_88_EXECUTABLE to EnergyPlus 8.8.0")
class Bestest600910Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runner = load("run")
        cls.checker = load("check")
        cls.oracle = load("oracle")
        cls.case = json.loads((COMPONENT / "cases.json").read_text())[0]
        cls.request = cls.case["request"]
        cls.output = cls.runner.run(
            {"request": cls.request},
            {"energyplus_executable": EXECUTABLE},
        )
        cls.envelope = {"request": cls.request, "result": cls.output["result"]}

    def test_two_same_weather_cases_match_local_run_references(self):
        envelope = copy.deepcopy(self.envelope)
        self.assertTrue(self.checker.check(envelope, {}))
        self.assertTrue(self.oracle.check(envelope, {
            "reference": self.case["expected"],
            "inputs": {"request": self.request},
            "scope": "BESTEST 600 and 910 Tucson annual simulation reproducibility",
        }))
        self.assertEqual([len(item["hourly"]) for item in self.output["result"]["scenarios"]], [8760, 8760])

    def test_checker_rejects_corrupted_annual_total(self):
        envelope = copy.deepcopy(self.envelope)
        envelope["result"]["scenarios"][0]["annual_heating_mwh"] += 0.01
        self.assertFalse(self.checker.check(envelope, {}))


if __name__ == "__main__":
    unittest.main()
