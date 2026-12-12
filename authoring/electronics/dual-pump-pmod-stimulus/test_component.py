"""Exercise the local KiCad and FreeRouting fabrication qualification."""

import importlib.util
import json
import os
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parent


def load(name):
    spec = importlib.util.spec_from_file_location(f"pmod_{name}", ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@unittest.skipUnless(os.environ.get("FREEROUTING_CLI"), "set FREEROUTING_CLI to the pinned local router")
class PmodFabricationTests(unittest.TestCase):
    def test_routes_board_and_passes_independent_fabrication_checks(self):
        runner = load("run")
        checker = load("check")
        oracle = load("oracle")
        case = json.loads((ROOT / "cases.json").read_text(encoding="utf-8"))[0]
        tools = {
            "kicad-cli": os.environ.get("KICAD_CLI", "/usr/bin/kicad-cli"),
            "freerouting-cli": os.environ["FREEROUTING_CLI"],
            "pcbnew-python": os.environ.get("PCBNEW_PYTHON", "/usr/bin/python3"),
        }
        request = case["request"]
        outputs = {
            "request": request,
            **runner.run({"request": request}, {"tools": tools}),
        }
        self.assertTrue(checker.check(outputs, {}))
        self.assertTrue(oracle.check(outputs, {
            "reference": case["expected"],
            "inputs": {"request": request},
            "scope": "KiCad PCB fabrication and DRC qualification",
        }))
        self.assertEqual(outputs["result"]["drc"], {"violation_count": 0, "unconnected_count": 0})


if __name__ == "__main__":
    unittest.main()
