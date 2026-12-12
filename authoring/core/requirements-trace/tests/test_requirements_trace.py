import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("requirements_run", ROOT / "run.py")
run_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run_module)
oracle_spec = importlib.util.spec_from_file_location(
    "requirements_oracle", ROOT / "oracle.py"
)
oracle_module = importlib.util.module_from_spec(oracle_spec)
oracle_spec.loader.exec_module(oracle_module)


class RequirementsTraceTests(unittest.TestCase):
    def test_cases_match_declared_outputs_and_independent_oracle(self):
        cases = json.loads((ROOT / "cases.json").read_text(encoding="utf-8"))
        for case in cases:
            with self.subTest(case=case["id"]):
                result = run_module.run({"request": case["request"]}, {})[
                    "verification_matrix"
                ]
                self.assertEqual(result, case["expected"])
                self.assertTrue(
                    oracle_module.check(
                        {"result": result},
                        {
                            "reference": case["expected"],
                            "inputs": {"request": case["request"]},
                        },
                    )
                )

    def test_duplicate_ids_are_rejected(self):
        request = {"requirements": [{"id": "R1"}, {"id": "R1"}]}
        with self.assertRaisesRegex(ValueError, "duplicate requirement id"):
            run_module.run({"request": request}, {})

    def test_missing_id_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "needs a nonempty id"):
            run_module.run({"request": {"requirements": [{}]}}, {})

    def test_oracle_rejects_dropped_requirement(self):
        case = json.loads((ROOT / "cases.json").read_text(encoding="utf-8"))[0]
        result = run_module.run({"request": case["request"]}, {})["verification_matrix"]
        result["rows"].pop()
        self.assertFalse(
            oracle_module.check(
                {"result": result},
                {"reference": case["expected"], "inputs": {"request": case["request"]}},
            )
        )


if __name__ == "__main__":
    unittest.main()
