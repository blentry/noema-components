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


class SurveyProductTests(unittest.TestCase):
    def test_creates_sqlite_artifact_and_reports(self):
        for case in CASES:
            with self.subTest(case=case["id"]):
                outputs = run.run({"request": case["request"]}, {})
                outputs["request"] = case["request"]
                params = {"inputs": {"request": case["request"]}, "reference": case["expected"]}
                self.assertTrue(check.check(outputs, params))
                self.assertTrue(oracle.check(outputs, params))

    def test_unknown_report_is_rejected(self):
        with self.assertRaises(ValueError):
            run.run({"request": {"report": "select * from sqlite_master;"}}, {})


if __name__ == "__main__":
    unittest.main()
