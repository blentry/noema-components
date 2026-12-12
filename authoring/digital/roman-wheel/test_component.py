import importlib.util
import json
import pathlib
import unittest

HERE = pathlib.Path(__file__).parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


run, check, oracle = load("run"), load("check"), load("oracle")
CASES = json.loads((HERE / "cases.json").read_text())


class WheelTests(unittest.TestCase):
    def test_installs_and_replays_both_revisions(self):
        for case in CASES:
            with self.subTest(case=case["id"]):
                outputs = run.run({"request": case["request"]}, {})
                outputs["request"] = case["request"]
                params = {"inputs": {"request": case["request"]}, "reference": case["expected"]}
                self.assertTrue(check.check(outputs, params))
                self.assertTrue(oracle.check(outputs, params))

    def test_rejects_values_outside_supported_range(self):
        with self.assertRaises(ValueError):
            run.run({"request": {"version": "1.0.0", "numbers": [4000]}}, {})


if __name__ == "__main__":
    unittest.main()
