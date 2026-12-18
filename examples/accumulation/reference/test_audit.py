"""Adversarial checks for the separate analytic reference, without Noema."""

from copy import deepcopy
from pathlib import Path
import unittest

from audit import audit
from oracle import evaluate, read_json
from results import result_for


HERE = Path(__file__).resolve().parent


class ReferenceTests(unittest.TestCase):
    def test_every_registered_perturbation_is_detected(self):
        cases = {p.stem: read_json(p) for p in (HERE / "fixtures").glob("*/*.json")}
        self.assertEqual(len(cases), 18)
        for case in cases.values():
            audit(case, {**case, "result": result_for(case, evaluate(case))})
        for attack in read_json(HERE / "counterexamples.json"):
            with self.subTest(attack=attack["id"]):
                case = cases[attack["fixture"]]
                submitted = deepcopy({**case, "result": result_for(case, evaluate(case))})
                target = submitted
                if "row" in attack:
                    target, = [row for row in target["result"]["rows"]
                               if all(row[k] == v for k, v in attack["row"].items())]
                *parts, leaf = attack["path"].strip("/").split("/")
                for key in parts:
                    target = target[int(key) if isinstance(target, list) else key]
                target[int(leaf) if isinstance(target, list) else leaf] = attack["wrong"]
                with self.assertRaises(ValueError):
                    audit(case, submitted)

    def test_between_samples(self):
        raw = read_json(HERE / "continuous-counterexample.json")
        inputs = {"model": raw["model"], "constraints": raw["constraints"],
                  "plans": {"idle": raw["plan"]}, "expected_scenario_ids": ["draw"],
                  "scenarios": {"draw": raw["scenario"]}}
        case = {"stage": "C", "id": "interior", "inputs": inputs}
        result = result_for(case, evaluate(case))
        self.assertEqual(result["rows"][0]["report"]["verdict"], "pass")
        self.assertEqual(result["decision"]["status"], "infeasible")


if __name__ == "__main__":
    unittest.main()
