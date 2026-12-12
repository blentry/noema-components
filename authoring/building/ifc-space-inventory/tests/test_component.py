import importlib.util
import json
import sys
import unittest
from pathlib import Path


COMPONENT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(f"ifc_{name}", COMPONENT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class IfcSpaceInventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runner = load("run")
        cls.checker = load("check")
        cls.oracle = load("oracle")
        cls.case = json.loads((COMPONENT / "cases.json").read_text())[0]
        cls.request = {"ifc_path": "resources/Two-Zone-IFC4.ifc"}

    def test_case_matches_explicit_quantity_references(self):
        output = self.runner.run({"request": self.request}, {})
        envelope = {"request": self.request, "result": output["result"]}
        self.assertEqual(output["result"]["floor_area_m2"], 192.0)
        self.assertTrue(self.checker.check(envelope, {}))
        self.assertTrue(self.oracle.check(envelope, {
            "reference": self.case["expected"],
            "inputs": {"request": self.request},
            "scope": "IFC4 explicit space floor area quantities in square metres",
        }))

    def test_checker_rejects_changed_total(self):
        output = self.runner.run({"request": self.request}, {})
        envelope = {"request": self.request, "result": output["result"]}
        envelope["result"]["floor_area_m2"] += 1.0
        self.assertFalse(self.checker.check(envelope, {}))


if __name__ == "__main__":
    unittest.main()
