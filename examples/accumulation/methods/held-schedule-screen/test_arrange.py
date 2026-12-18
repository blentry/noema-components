"""Synthetic wiring tests using the actual propagation, limits and trade-review code."""

import unittest
from copy import deepcopy
from json import dumps, loads
from pathlib import Path
from runpy import run_path

HERE = Path(__file__).resolve().parent
AUTHORING = HERE.parents[3] / "authoring"
LIMITS = HERE.parent / "sampled-window-limits"
HELD = AUTHORING / "studies/held-sequence"
ENGINEERING = AUTHORING / "core/engineering-study"

arrange = run_path(str(HERE / "arrange.py"))
verify = run_path(str(HERE / "verify.py"))["check"]
propagate = run_path(str(HELD / "propagate.py"))["run"]
sequence_check = run_path(str(HELD / "check_sequence.py"))["check"]
limits = run_path(str(LIMITS / "run.py"))["run"]
limits_check = run_path(str(LIMITS / "check.py"))["check"]
trace = run_path(str(AUTHORING / "core/requirements-trace/run.py"))["run"]
compare = run_path(str(ENGINEERING / "run.py"))["run"]
comparison_check = run_path(str(ENGINEERING / "check.py"))["check"]


def _plan(cost, left, right):
    return {"cost": cost, "samples": [{"a/b": left}, {"a/b": right}]}


def _fixture():
    return {
        "model": {
            "hold": "zoh", "dt_s": 1, "state_units": ["m", "K"], "conditions": ["declared coefficients"],
            "A": [[0, 0], [0, 0]], "channels": [
                {"name": "\u03b4", "unit": "K/s", "column": [0, 1]},
                {"name": "a/b", "unit": "m/s", "column": [1, 0]},
            ],
        },
        "study": {
            "initial": [0, 10], "plans": {"c": _plan(5, 1, -1), "a~b": _plan(2, 1, 0), "z": _plan(0, 3, -2)},
            "cost_unit": "unit", "expected_scenario_ids": ["s~1", "s/1"],
            "scenarios": {"s/1": [{"\u03b4": 0}, {"\u03b4": 1}], "s~1": [{"\u03b4": -1}, {"\u03b4": 0}]},
            "excluded": [],
        },
        "policy": {"dt_s": 1, "state_names": ["x", "y"], "windows": [
            {"id": "box/~", "index": 0, "state": "x", "unit": "m", "start_step": 0, "end_step": 2,
             "min": 0, "max": 1},
            {"id": "late", "index": 1, "state": "y", "unit": "K", "start_step": 1, "end_step": 2, "min": 9},
        ]},
    }


def _criteria(data):
    return arrange["criteria"]({key: data[key] for key in ("model", "study", "policy", "rows")}, {})


def _conclude(data):
    return arrange["conclude"]({key: data[key] for key in ("study", "comparison")}, {})


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        self.inputs = _fixture()
        self.study = self.inputs["study"]

    def screen(self, status, frontier):
        model, policy = self.inputs["model"], self.inputs["policy"]
        data = deepcopy(self.inputs)
        pairs = arrange["expand"]({"model": model, "study": self.study}, {})
        data["pairs"] = pairs
        rows = data["rows"] = []
        # For A=0 and dt=1 the exact transition is I with the supplied columns.
        transition = {"value": {
            "hold": "zoh", "dt_s": 1, "state_units": model["state_units"], "conditions": model["conditions"],
            "channel_units": {c["name"]: c["unit"] for c in model["channels"]},
            "F": [[1, 0], [0, 1]], "G": {c["name"]: c["column"] for c in model["channels"]},
        }}
        for pair in pairs:
            args = {"report": transition, "sequence": pair["sequence"]}
            actual = propagate(args, {})
            self.assertTrue(sequence_check({**args, **actual}, {}))
            args = {**actual, "policy": policy}
            report = limits(args, {})
            self.assertTrue(limits_check({**args, **report}, {}))
            rows.append({"plan": pair["plan"], "scenario": pair["scenario"], **actual, **report})
        request = data["request"] = _criteria(data)
        matrix = trace({"request": {"requirements": request["requirements"]}}, {})["verification_matrix"]
        comparison = compare({"request": request, "matrix": matrix}, {})["result"]
        self.assertTrue(comparison_check({"request": request, "result": comparison}, {}))
        data["comparison"] = comparison
        decision = data["decision"] = _conclude(data)
        self.assertEqual(decision["status"], status)
        self.assertEqual(decision["frontier"], frontier)
        self.assertEqual(decision["selected"], frontier[0] if status == "selected" else None)
        self.assertEqual(decision["physical_applicability"], "unknown")
        self.assertTrue(verify(loads(dumps(data, sort_keys=True)), {}))
        return data

    def test_cost_is_the_only_objective_and_both_sides_of_each_window_are_allocated(self):
        original = deepcopy(self.inputs)
        data = self.screen("selected", ["a~b"])
        self.assertEqual(self.inputs, original)
        rules = data["request"]["criteria"]
        self.assertEqual([k for k, rule in rules.items() if rule["objective"] != "none"], ["cost"])
        self.assertEqual(len(rules), 9)
        self.assertEqual(data["decision"]["costs"], {"a~b": 2, "c": 5, "z": 0})
        self.assertEqual(data["comparison"]["findings"]["z"]["outside"], [
            "/scenarios/s~01/windows/box~1~0/max", "/scenarios/s~11/windows/box~1~0/max",
        ])
        self.assertEqual(data["pairs"][0]["sequence"]["samples"], [{"\u03b4": -1, "a/b": 1}, {"\u03b4": 0, "a/b": 0}])
        self.assertEqual(data["rows"][0]["report"]["conditions"], ["declared coefficients"])

    def test_equal_costs_are_not_broken_by_id(self):
        self.study["plans"]["c"]["cost"] = 2
        data = self.screen("tie", ["a~b", "c"])
        data["comparison"].update(status="eligible", frontier=["a~b"])
        data["decision"] = _conclude(data)
        self.assertFalse(verify(data, {}))

    def test_declared_exclusions_are_hard_constraints_with_basis(self):
        self.study["excluded"] = [{"plan": "a~b", "scenario": "s/1", "basis": "excluded pairing"}]
        data = self.screen("selected", ["c"])
        self.assertEqual(len(data["rows"]), 6)
        key = "/scenarios/s~11/allowed"
        self.assertEqual(data["comparison"]["findings"]["a~b"]["outside"], [key])
        self.assertEqual(data["request"]["designs"][0]["observations"][key]["basis"], "excluded pairing")
        self.study["excluded"].append({"plan": "c", "scenario": "s~1", "basis": "other restriction"})
        self.screen("infeasible", [])

    def test_one_lower_breach_is_infeasible(self):
        self.study["scenarios"]["s~1"][0]["\u03b4"] = -2
        self.screen("infeasible", [])

    def test_missing_scenarios_are_gaps_even_for_excluded_plans(self):
        self.study["scenarios"].pop("s/1")
        self.study["excluded"].append({"plan": "c", "scenario": "s/1", "basis": "not allowed"})
        data = self.screen("incomplete", [])
        self.assertEqual(len(data["pairs"]), 3)
        self.assertEqual(data["decision"]["missing_scenario_ids"], ["s/1"])
        for result in data["comparison"]["findings"].values():
            self.assertEqual(len(result["gaps"]), 3)
        self.study["scenarios"].clear()
        data = self.screen("incomplete", [])
        self.assertEqual(data["pairs"], [])
        self.assertEqual(data["decision"]["missing_scenario_ids"], ["s~1", "s/1"])
        data["comparison"].update(status="eligible", frontier=["z"])
        self.assertEqual(_conclude(data)["frontier"], [])
        self.assertFalse(verify(data, {}))

    def test_empty_disturbance_samples_and_pair_limit(self):
        self.inputs["model"]["channels"].pop(0)
        ids = [str(i) for i in range(8)]
        self.study.update(expected_scenario_ids=ids, scenarios={name: [{}, {}] for name in ids},
                          plans={name: _plan(int(name), 1, 0) for name in ids})
        data = self.screen("selected", ["0"])
        self.assertEqual(len(data["pairs"]), 64)
        ids.append("absent")
        with self.assertRaises(ValueError):
            arrange["expand"]({"model": self.inputs["model"], "study": self.study}, {})

    def test_invalid_studies_cannot_expand(self):
        for mutate in (
            lambda m, s: s.update(extra=0),
            lambda m, s: s.update(cost_unit="  "),
            lambda m, s: s.update(initial=[False, 10]),
            lambda m, s: s.update(initial=[0]),
            lambda m, s: s["plans"]["z"].update(cost=-1),
            lambda m, s: s["plans"]["z"].update(cost=float("nan")),
            lambda m, s: s["plans"]["z"].update(cost=True),
            lambda m, s: s["plans"]["z"]["samples"].pop(),
            lambda m, s: s["scenarios"]["s/1"].pop(),
            lambda m, s: s["scenarios"].update(extra=[{}, {}]),
            lambda m, s: s["scenarios"]["s/1"][0].update({"a/b": 4}),
            lambda m, s: s["scenarios"]["s/1"][0].update({"extra": 4}),
            lambda m, s: s["scenarios"]["s/1"][0].clear(),
            lambda m, s: s["scenarios"]["s/1"][0].update({"\u03b4": float("inf")}),
            lambda m, s: s["expected_scenario_ids"].append("s/1"),
            lambda m, s: s.update(excluded=[{"plan": "z", "scenario": "s/1", "basis": " "}]),
            lambda m, s: s.update(excluded=[{"plan": "z", "scenario": "absent", "basis": "a"}]),
            lambda m, s: s.update(excluded=2 * [{"plan": "z", "scenario": "s/1", "basis": "a"}]),
            lambda m, s: m["channels"].append(m["channels"][0]),
            lambda m, s: m["channels"][0].update(column=[1]),
            lambda m, s: m.update(dt_s=float("inf")),
        ):
            with self.subTest(line=mutate.__code__.co_firstlineno), self.assertRaises(ValueError):
                inputs = _fixture()
                mutate(inputs["model"], inputs["study"])
                arrange["expand"]({"model": inputs["model"], "study": inputs["study"]}, {})

    def test_missing_or_displaced_repeat_rows_are_not_missing_scenarios(self):
        valid = self.screen("selected", ["a~b"])
        for mutate in (
            lambda d: d["rows"].reverse(),
            lambda d: d["rows"].pop(),
            lambda d: d["rows"].append(d["rows"][0]),
            lambda d: d["rows"][0]["report"]["windows"].reverse(),
            lambda d: d["rows"][0]["report"]["windows"][0].update(index=False),
            lambda d: d["rows"][-1]["report"]["windows"][0].update(first_violation=True),
            lambda d: d["rows"][0]["report"].update(conditions=[]),
            lambda d: d["rows"][0]["trajectory"].update(dt_s=0.2),
            lambda d: d["rows"][0]["trajectory"].update(dt_s=True),
            lambda d: d["policy"]["windows"][0].update(unit="s"),
            lambda d: d["policy"]["windows"][0].update(id="late"),
            lambda d: d["policy"]["windows"][0].update(max=float("nan")),
        ):
            with self.subTest(line=mutate.__code__.co_firstlineno):
                data = deepcopy(valid)
                mutate(data)
                with self.assertRaises(ValueError):
                    _criteria(data)
                self.assertFalse(verify(data, {}))

    def test_independent_wiring_check_rejects_tampering(self):
        valid = self.screen("selected", ["a~b"])
        key = "/scenarios/s~01/windows/box~1~0/min"
        for mutate in (
            lambda d: d["pairs"].reverse(),
            lambda d: d["pairs"][0]["sequence"]["samples"][0].update({"\u03b4": 1}),
            lambda d: d["pairs"][0]["sequence"]["samples"][0].update({"a/b": True}),
            lambda d: d["pairs"][1]["sequence"]["channel_units"].update({"a/b": "K"}),
            lambda d: d["rows"][0]["report"]["windows"][0].update(min_step=False),
            lambda d: d["rows"][0]["report"].update(physical_applicability="pass"),
            lambda d: d["rows"][0]["trajectory"]["states"][2].reverse(),
            lambda d: d["request"]["criteria"][key].update(min=-1),
            lambda d: d["request"]["criteria"]["cost"].update(objective="max"),
            lambda d: d["request"]["designs"][0]["observations"][key].update(basis="elsewhere"),
            lambda d: d["request"]["designs"][0]["observations"][key].update(value=False),
            lambda d: d["request"]["designs"][0]["observations"]["cost"].update(value=1),
            lambda d: d["request"]["designs"][0]["observations"].pop(key),
            lambda d: d["comparison"]["trace"]["rows"][0].update(status="needs_clarification"),
            lambda d: d["comparison"]["findings"]["z"].update(outside=[]),
            lambda d: d["decision"].update(selected="c"),
            lambda d: d["decision"].update(physical_applicability="pass"),
        ):
            with self.subTest(line=mutate.__code__.co_firstlineno):
                data = deepcopy(valid)
                mutate(data)
                self.assertFalse(verify(data, {}))

    def test_wrong_front_and_stale_same_ranking_comparison_are_rejected(self):
        data = self.screen("selected", ["a~b"])
        data["comparison"]["frontier"] = ["c"]
        data["decision"] = _conclude(data)
        self.assertFalse(verify(data, {}))
        self.study["plans"]["c"]["cost"] = 10
        new = self.screen("selected", ["a~b"])
        new["comparison"]["boundary"] = data["comparison"]["boundary"]
        self.assertFalse(verify(new, {}))


if __name__ == "__main__":
    unittest.main()
