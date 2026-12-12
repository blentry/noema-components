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
CASE = json.loads((HERE / "cases.json").read_text())[0]


class DigitModelTests(unittest.TestCase):
    def test_training_artifact_and_published_holdout(self):
        request = CASE["request"]
        outputs = run.run({"request": request}, {})
        outputs["request"] = request
        params = {"inputs": {"request": request}, "reference": CASE["expected"]}
        self.assertEqual(outputs["result"]["training_rows"], 3823)
        self.assertEqual(outputs["result"]["test_rows"], 1797)
        self.assertTrue(check.check(outputs, params))
        self.assertTrue(oracle.check(outputs, params))

    def test_rejects_wrong_dimension(self):
        with self.assertRaises(ValueError):
            run.run({"request": {"queries": [[0, 1]]}}, {})


if __name__ == "__main__":
    unittest.main()
