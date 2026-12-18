"""Standalone tests for the two-tank mapping and physical balance."""

import runpy
import unittest
from copy import deepcopy
from math import exp, log
from pathlib import Path


tanks = runpy.run_path(str(Path(__file__).with_name("tanks.py")))


def example():
    return {
        "model": {"initial_V1_m3": 2, "initial_V2_m3": 3, "k_per_s": 0,
                  "dt_s": 0.5, "steps": 2},
        "plans": {"fill": {"pump_rate_m3_per_s": [2, 1]}},
        "expected_scenario_ids": ["draw"],
        "scenarios": {"draw": {"demand_rate_m3_per_s": 1}},
        "constraints": {"max_V1_m3": 4, "max_V2_m3": 4, "min_terminal_V2_m3": 2},
    }


def counterexample():
    # Public continuous-counterexample.json: two acceptable boundaries hide a V2 peak.
    return {
        "model": {"initial_V1_m3": 8.9, "initial_V2_m3": 5.9, "k_per_s": 0.1,
                  "dt_s": 1, "steps": 1},
        "plans": {"idle": {"pump_rate_m3_per_s": [0]}},
        "expected_scenario_ids": ["outlet"],
        "scenarios": {"outlet": {"demand_rate_m3_per_s": 0.285}},
        "constraints": {"max_V1_m3": 9, "max_V2_m3": 5.902, "min_terminal_V2_m3": 1.8},
    }


def completed(data, states):
    """Supply a hand-derived trajectory; only policy bindings matter to the physics check."""
    mapped = tanks["prepare"](data, {})
    study, model = mapped["study"], mapped["model"]
    plan, = data["plans"]
    scenario, = data["scenarios"]
    trajectory = {
        "hold": "zoh", "dt_s": data["model"]["dt_s"], "state_units": ["m3", "m3"],
        "channel_units": {"pump": "m3/s", "demand": "m3/s"}, "states": states,
        "conditions": model["conditions"].copy(),
    }
    report = {"conditions": model["conditions"].copy(), "physical_applicability": "unknown",
              "windows": mapped["policy"]["windows"]}
    row = {"plan": plan, "scenario": scenario, "trajectory": trajectory, "report": report}
    decision = {"cost_unit": "m3", "costs": {plan: study["plans"][plan]["cost"]},
                "frontier": [], "selected": None, "status": "infeasible",
                "missing_scenario_ids": [], "physical_applicability": "unknown"}
    return {**data, "result": {"rows": [row], "decision": decision, "excluded": study["excluded"]}}


def uncoupled():
    data = completed(example(), [[2, 3], [3, 2.5], [3.5, 2]])
    data["result"]["decision"].update(status="selected", selected="fill", frontier=["fill"])
    return data


def peak():
    # At t=1: S=14.8-0.285 and D=1.425+(3-1.425)*exp(-0.2).
    total, diff = 14.515, 1.425 + 1.575 * exp(-0.2)
    return completed(counterexample(), [[8.9, 5.9], [(total + diff) / 2, (total - diff) / 2]])


class TankTests(unittest.TestCase):
    def assert_rejected(self, inputs):
        self.assertFalse(tanks["check"](inputs, {}))
        with self.assertRaises(ValueError):
            tanks["account"](inputs, {})

    def test_physical_mapping_and_closed_constraints(self):
        raw = example()
        raw["model"]["k_per_s"] = 0.125
        original = deepcopy(raw)
        prepared = tanks["prepare"](raw, {})
        self.assertEqual(raw, original)
        self.assertEqual(set(prepared), {"model", "policy", "study"})
        model = prepared["model"]
        self.assertEqual(model["A"], [[-0.125, 0.125], [0.125, -0.125]])
        self.assertEqual(model["channels"], [
            {"name": "pump", "unit": "m3/s", "column": [1, 0]},
            {"name": "demand", "unit": "m3/s", "column": [0, -1]},
        ])
        self.assertEqual(model["state_units"], ["m3", "m3"])
        self.assertEqual(model["hold"], "zoh")
        self.assertEqual(model["dt_s"], 0.5)
        self.assertTrue(model["conditions"])
        self.assertEqual(prepared["study"], {
            "initial": [2, 3], "cost_unit": "m3", "expected_scenario_ids": ["draw"],
            "plans": {"fill": {"samples": [{"pump": 2}, {"pump": 1}], "cost": 1.5}},
            "scenarios": {"draw": [{"demand": 1}, {"demand": 1}]}, "excluded": [],
        })
        self.assertEqual(prepared["policy"], {
            "state_names": ["V1", "V2"], "dt_s": 0.5,
            "windows": [
                {"id": "V1", "state": "V1", "index": 0, "unit": "m3",
                 "start_step": 0, "end_step": 2, "min": 0, "max": 4},
                {"id": "V2", "state": "V2", "index": 1, "unit": "m3",
                 "start_step": 0, "end_step": 2, "min": 0, "max": 4},
                {"id": "terminal", "state": "V2", "index": 1, "unit": "m3",
                 "start_step": 2, "end_step": 2, "min": 2},
            ],
        })

    def test_interior_peak_excludes_only_the_affected_pair(self):
        data = counterexample()
        data["scenarios"]["faster"] = {"demand_rate_m3_per_s": 0.4}
        data["expected_scenario_ids"].append("faster")
        excluded = tanks["prepare"](data, {})["study"]["excluded"]
        item, = excluded
        self.assertEqual(set(item), {"plan", "scenario", "basis"})
        self.assertEqual((item["plan"], item["scenario"]), ("idle", "outlet"))
        self.assertIn("V2", item["basis"])
        self.assertIn("segment 1", item["basis"])
        self.assertIn("5.902", item["basis"])

    def test_no_exchange_no_interior_extremum_even_if_a_sample_fails(self):
        data = example()
        data["constraints"]["max_V1_m3"] = 2.5
        self.assertEqual(tanks["prepare"](data, {})["study"]["excluded"], [])

    def test_first_tank_peak_and_second_tank_dry_between_valid_endpoints(self):
        for v1, v2, dt, pump, cap, total, diff, tank, offset in (
            (2, 3, 1, 0, 2.1, 3, 1 - 2 * exp(-2), 1, log(2) / 2),
            (0.1, 0.1, 2, 4, 4, 4.2, 3 - 3 * exp(-4), 2, log(3) / 2),
        ):
            with self.subTest(tank=tank):
                data = example()
                data["model"].update(initial_V1_m3=v1, initial_V2_m3=v2, k_per_s=1, steps=1, dt_s=dt)
                data["plans"]["fill"]["pump_rate_m3_per_s"] = [pump]
                data["scenarios"]["draw"]["demand_rate_m3_per_s"] = 2
                data["constraints"].update(max_V1_m3=cap, min_terminal_V2_m3=0)
                inputs = completed(data, [[v1, v2], [(total + diff) / 2, (total - diff) / 2]])
                balance, = tanks["account"](inputs, {})["balances"]
                self.assertIsNone(balance["first_sampled_bound_violation"])
                self.assertFalse(balance["physical_terminal_supported"])
                point, = balance["interior_violations"]
                self.assertEqual(point["tank"], tank)
                self.assertAlmostEqual(point["offset_s"], offset)
                if tank == 1:
                    self.assertGreater(point["volume_m3"], cap)
                else:
                    self.assertLess(point["volume_m3"], 0)

    def test_zero_coupling_account_and_terminal_threshold_are_separate(self):
        data = example()
        data["constraints"]["min_terminal_V2_m3"] = 2.1
        inputs = completed(data, [[2, 3], [3, 2.5], [3.5, 2]])
        original = deepcopy(inputs)
        self.assertTrue(tanks["check"](inputs, {}))
        account = tanks["account"](inputs, {})
        self.assertEqual(inputs, original)
        self.assertEqual(account["verdict"], "pass")
        self.assertNotIn("conditions", account)
        self.assertEqual(account["model_scope"], inputs["result"]["rows"][0]["trajectory"]["conditions"])
        self.assertEqual(account["pumped_m3"], {"fill": 1.5})
        balance, = account["balances"]
        self.assertTrue(balance["physical_terminal_supported"])
        self.assertIsNone(balance["first_sampled_bound_violation"])
        self.assertEqual(balance["transfer_1_to_2_m3"], 0)
        self.assertEqual(balance["demand_m3"], 1)
        self.assertEqual(balance["delta_V1_m3"], 1.5)
        self.assertEqual(balance["delta_V2_m3"], -1)
        self.assertEqual(balance["total_residual_m3"], 0)

    def test_signed_exchange_from_the_second_tank(self):
        data = example()
        data["model"].update(steps=1, dt_s=log(2), k_per_s=0.5)
        data["plans"]["fill"]["pump_rate_m3_per_s"] = [0]
        data["scenarios"]["draw"]["demand_rate_m3_per_s"] = 0
        # Fixed total, negative difference halved in one step.
        inputs = completed(data, [[2, 3], [2.25, 2.75]])
        balance, = tanks["account"](inputs, {})["balances"]
        self.assertAlmostEqual(balance["transfer_1_to_2_m3"], -0.25)
        self.assertAlmostEqual(balance["V1_residual_m3"], 0)
        self.assertAlmostEqual(balance["V2_residual_m3"], 0)

    def test_same_unit_swap_preserves_total_but_not_the_tanks(self):
        inputs = uncoupled()
        inputs["result"]["rows"][0]["trajectory"]["states"][1].reverse()
        self.assert_rejected(inputs)
        inputs = uncoupled()
        columns = inputs["result"]["rows"][0]["report"]["windows"]
        columns[0]["index"], columns[1]["index"] = 1, 0
        self.assert_rejected(inputs)

    def test_interior_peak_invalidates_a_sampled_terminal(self):
        inputs = peak()
        samples = inputs["result"]["rows"][0]["trajectory"]["states"]
        self.assertTrue(all(0 <= v1 <= 9 and 0 <= v2 <= 5.902 for v1, v2 in samples))
        account = tanks["account"](inputs, {})
        self.assertEqual(account["exclusions"], inputs["result"]["excluded"])
        balance, = account["balances"]
        self.assertFalse(balance["physical_terminal_supported"])
        self.assertIsNone(balance["first_sampled_bound_violation"])
        point, = balance["interior_violations"]
        self.assertEqual((point["tank"], point["segment"]), (2, 1))
        self.assertAlmostEqual(point["offset_s"], 5 * log(21 / 19))
        self.assertGreater(point["volume_m3"], 5.902)

    def test_exceeded_capacity_and_later_dry_tank_are_counterfactual(self):
        data = example()
        data["constraints"]["max_V1_m3"] = 2.75
        data["scenarios"]["draw"]["demand_rate_m3_per_s"] = 4
        inputs = completed(data, [[2, 3], [3, 1], [3.5, -1]])
        balance, = tanks["account"](inputs, {})["balances"]
        self.assertFalse(balance["physical_terminal_supported"])
        self.assertEqual(balance["first_sampled_bound_violation"], 1)
        self.assertEqual(balance["interior_violations"], [])

    def test_sampled_and_interior_breaches_disallow_frontier_and_selection(self):
        bad_sample = uncoupled()
        bad_sample["constraints"]["max_V1_m3"] = 3
        bad_sample["result"]["rows"][0]["report"]["windows"][0]["max"] = 3
        bad_sample["result"]["decision"].update(status="infeasible", frontier=[], selected=None)
        for inputs in (bad_sample, peak()):
            self.assertTrue(tanks["check"](inputs, {}))
            name = inputs["result"]["rows"][0]["plan"]
            for field, value in (("frontier", [name]), ("selected", name)):
                with self.subTest(plan=name, field=field):
                    forged = deepcopy(inputs)
                    forged["result"]["decision"][field] = value
                    self.assert_rejected(forged)

    def test_exclusion_evidence_must_match_the_intervals(self):
        for key, value in (("plan", "other"), ("scenario", "other"), ("basis", ""),
                           ("basis", "Unrelated reason")):
            data = peak()
            data["result"]["excluded"][0][key] = value
            self.assert_rejected(data)
        for excluded in ([], None, peak()["result"]["excluded"] * 2):
            data = peak()
            data["result"]["excluded"] = excluded
            self.assert_rejected(data)
        data = uncoupled()
        data["result"]["excluded"] = peak()["result"]["excluded"]
        self.assert_rejected(data)
        data = uncoupled()
        del data["result"]["excluded"]
        self.assert_rejected(data)

    def test_incomplete_study_keeps_costs_and_only_observed_scenario_rows(self):
        data = uncoupled()
        data["expected_scenario_ids"].append("unavailable")
        decision = data["result"]["decision"]
        decision.update(status="incomplete", missing_scenario_ids=["unavailable"], frontier=[], selected=None)
        self.assertTrue(tanks["check"](data, {}))
        ledger = tanks["account"](data, {})
        self.assertEqual(ledger["missing_scenario_ids"], ["unavailable"])
        self.assertEqual(ledger["status"], "incomplete")
        self.assertEqual(ledger["pumped_m3"], {"fill": 1.5})
        for change in ({"status": "complete"}, {"missing_scenario_ids": []}, {"costs": {}},
                       {"frontier": ["fill"]}, {"selected": "fill"}):
            forged = deepcopy(data)
            forged["result"]["decision"].update(change)
            self.assert_rejected(forged)
        data["scenarios"] = {}
        decision["missing_scenario_ids"].append("draw")
        self.assert_rejected(data)
        data["result"]["rows"] = []
        ledger = tanks["account"](data, {})
        self.assertEqual(ledger["balances"], [])
        self.assertEqual(ledger["pumped_m3"], {"fill": 1.5})

    def test_domain_rejects_unsupported_extensions_and_invalid_units(self):
        for path, changes in (
            ((), {"overflow": "spill"}),
            (("model",), {"leak_m3_per_s": 0.01}),
            (("model",), {"flow_law": "sqrt_head"}),
            (("model",), {"k_per_s": -0.1}),
            (("model",), {"initial_V2_m3": -1}),
            (("model",), {"dt_s": 0}),
            (("model",), {"steps": True}),
            (("model",), {"steps": 2.0}),
            (("constraints",), {"min_terminal_V2_m3": float("nan")}),
            (("constraints",), {"max_V1_m3": -1}),
            (("plans", "fill"), {"pump_rate_L_per_s": [2, 1]}),
            (("plans", "fill"), {"pump_rate_m3_per_s": [1, -2]}),
            (("plans", "fill"), {"pump_rate_m3_per_s": [1, True]}),
            (("plans", "fill"), {"pump_rate_m3_per_s": [1]}),
            (("scenarios", "draw"), {"demand_rate_m3_per_s": [1, 2]}),
            (("scenarios", "draw"), {"demand_rate_m3_per_s": float("inf")}),
            (("scenarios",), {"new": {"demand_rate_m3_per_s": 1}}),
            ((), {"expected_scenario_ids": ["draw", "draw"]}),
        ):
            with self.subTest(path=path, changes=changes):
                data = uncoupled()
                target = data
                for name in path:
                    target = target[name]
                target.update(changes)
                self.assert_rejected(data)
                del data["result"]
                with self.assertRaises(ValueError):
                    tanks["prepare"](data, {})
        with self.assertRaises(ValueError):
            tanks["prepare"](example(), {"clip": True})

    def test_reject_changed_units_identities_conditions_and_costs(self):
        trace = ("rows", 0, "trajectory")
        report = ("rows", 0, "report")
        for path, changes in (
            (("decision",), {"costs": {"fill": 3}}),
            (("decision",), {"costs": {"fill": 1.5, "other": 0}}),
            (("decision",), {"cost_unit": "m3/s"}),
            (("decision",), {"physical_applicability": "pass"}),
            (("decision",), {"frontier": ["other"]}),
            (("decision",), {"missing_scenario_ids": ["draw"]}),
            (("rows", 0), {"scenario": "unavailable"}),
            (("rows", 0), {"plan": "renamed"}),
            (trace, {"state_units": ["L", "m3"]}),
            (trace, {"channel_units": {"pump": "m3", "demand": "m3/s"}}),
            (trace, {"hold": "linear"}),
            (trace, {"dt_s": 1}),
            (trace, {"conditions": []}),
            (trace, {"states": [[2, 3], [3, 2.5]]}),
            (trace, {"states": [[2, 3], [3, 2.5], [3.5, None]]}),
            (report, {"conditions": []}),
            (report, {"physical_applicability": "pass"}),
            ((*report, "windows", 0), {"state": "V2"}),
            ((*report, "windows", 1), {"unit": "L"}),
            ((*report, "windows", 1), {"max": 6}),
            ((*report, "windows", 2), {"min": 1.8}),
            ((*report, "windows", 2), {"start_step": 0}),
            ((*report, "windows", 2), {"index": True}),
        ):
            with self.subTest(path=path, changes=changes):
                data = uncoupled()
                target = data["result"]
                for key in path:
                    target = target[key]
                target.update(changes)
                self.assert_rejected(data)

    def test_one_unsafe_scenario_vetoes_only_its_plan(self):
        inputs = uncoupled()
        inputs["expected_scenario_ids"].append("empty")
        inputs["scenarios"]["empty"] = {"demand_rate_m3_per_s": 4}
        result = inputs["result"]
        row = deepcopy(result["rows"][0])
        row["scenario"] = "empty"
        row["trajectory"]["states"] = [[2, 3], [3, 1], [3.5, -1]]
        result["rows"].insert(0, row)
        self.assert_rejected(inputs)
        result["decision"].update(status="infeasible", selected=None, frontier=[])
        self.assertTrue(tanks["check"](inputs, {}))
        result["rows"][0] = deepcopy(result["rows"][1])
        self.assert_rejected(inputs)

    def test_equal_flow_does_not_invent_a_stationary_point(self):
        data = example()
        data["model"].update(initial_V1_m3=4, initial_V2_m3=2, k_per_s=0.5)
        data["plans"]["fill"]["pump_rate_m3_per_s"] = [1, 1]
        inputs = completed(data, [[4, 2], [4, 2], [4, 2]])
        inputs["result"]["decision"].update(status="selected", selected="fill", frontier=["fill"])
        balance, = tanks["account"](inputs, {})["balances"]
        self.assertTrue(balance["physical_terminal_supported"])
        self.assertEqual(balance["interior_violations"], [])
        self.assertAlmostEqual(balance["transfer_1_to_2_m3"], 1)


if __name__ == "__main__":
    unittest.main()
