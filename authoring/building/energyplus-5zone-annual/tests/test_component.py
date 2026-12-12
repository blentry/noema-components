import importlib.util
import json
import os
import sys
import unittest
from pathlib import Path


COMPONENT = Path(__file__).resolve().parents[1]
EXECUTABLE = os.environ.get("ENERGYPLUS_EXECUTABLE")


def load_module(name):
    spec = importlib.util.spec_from_file_location(name, COMPONENT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@unittest.skipUnless(EXECUTABLE, "set ENERGYPLUS_EXECUTABLE to a pinned EnergyPlus 26.2.0 binary")
class EnergyPlusAnnualCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.run_module = load_module("run")
        cls.check_module = load_module("check")
        cls.oracle_module = load_module("oracle")
        cls.case = json.loads((COMPONENT / "cases.json").read_text())[0]
        cls.output = cls.run_module.run(
            {"request": cls.case["request"]},
            {"energyplus_executable": EXECUTABLE},
        )
        cls.envelope = {
            "request": cls.case["request"],
            "result": cls.output["result"],
        }

    def test_annual_run_matches_pinned_case_reference(self):
        self.assertEqual(len(self.output["result"]["series"]), 8760)
        self.assertTrue(self.check_module.check(self.envelope, {}))
        self.assertTrue(self.oracle_module.check(self.envelope, {
            "reference": self.case["expected"],
            "inputs": {"request": self.case["request"]},
            "scope": "EnergyPlus 26.2.0 5ZoneAirCooled with pinned Chicago TMY3 input",
            "atol": self.case["atol"],
            "rtol": self.case["rtol"],
        }))

    def test_checker_rejects_changed_annual_energy(self):
        original = self.envelope["result"]["annual_energy_kwh"]["facility_electricity"]
        self.envelope["result"]["annual_energy_kwh"]["facility_electricity"] = original + 1.0
        self.assertFalse(self.check_module.check(self.envelope, {}))
        self.envelope["result"]["annual_energy_kwh"]["facility_electricity"] = original


if __name__ == "__main__":
    unittest.main()
