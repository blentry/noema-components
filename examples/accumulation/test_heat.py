"""Synthetic heat-system examples; no fixture or solver dependency."""

import runpy
import unittest
from copy import deepcopy
from math import inf, log, nan
from pathlib import Path


heat = runpy.run_path(str(Path(__file__).with_name("heat.py")))


def example():
    return {
        "model": {
            "Cth_J_per_K": 8,
            "G_W_per_K": 2,
            "initial_temperature_K": 300,
            "dt_s": 0.5,
            "steps": 2,
        },
        "plans": {"pulse": {"power_W": [16, 0]}, "level": {"power_W": [8, 8]}},
        "expected_scenario_ids": ["cool", "warm"],
        "scenarios": {
            "warm": {"ambient_temperature_K": 302},
            "cool": {"ambient_temperature_K": 298},
        },
        "constraints": {"max_sample_temperature_K": 301, "min_terminal_temperature_K": 300},
    }


def completed():
    inputs = example()
    # With dt = (C/G) log 2, each step goes halfway to Ta + P/G.
    dt = inputs["model"]["dt_s"] = 4 * log(2)
    prepared = heat["prepare"](inputs, {})
    readings = {
        ("pulse", "cool"): [300, 303, 300.5],
        ("level", "cool"): [300, 301, 301.5],
        ("level", "warm"): [300, 303, 304.5],
        ("pulse", "warm"): [300, 305, 303.5],
    }
    rows = []
    for (plan, scenario), samples in readings.items():
        trajectory = {
            "dt_s": dt, "hold": "zoh", "state_units": ["K"],
            "channel_units": {"power": "W", "ambient": "K"},
            "conditions": prepared["model"]["conditions"].copy(),
            "states": [[t] for t in samples],
        }
        # Only coordinate and rule fields are consumed by the physical check.
        report = {
            "windows": deepcopy(prepared["policy"]["windows"]),
            "conditions": trajectory["conditions"].copy(), "physical_applicability": "unknown",
        }
        rows.append({"plan": plan, "scenario": scenario, "trajectory": trajectory, "report": report})
    decision = {"cost_unit": "J", "costs": {"level": 16 * dt, "pulse": 16 * dt}}
    return {**inputs, "result": {"rows": rows, "decision": decision}}


class HeatTests(unittest.TestCase):
    def test_held_mapping_and_energy_not_average_power(self):
        inputs = example()
        original = deepcopy(inputs)
        prepared = heat["prepare"](inputs, {})
        self.assertEqual(inputs, original)
        self.assertEqual(set(prepared), {"model", "policy", "study"})
        model = prepared["model"]
        self.assertEqual(model["A"], [[-0.25]])
        self.assertEqual(model["state_units"], ["K"])
        self.assertEqual(model["hold"], "zoh")
        self.assertEqual(model["dt_s"], 0.5)
        self.assertIn("radiation", " ".join(model["conditions"]).lower())
        self.assertEqual(model["channels"], [
            {"name": "power", "unit": "W", "column": [0.125]},
            {"name": "ambient", "unit": "K", "column": [0.25]},
        ])
        self.assertEqual(prepared["study"], {
            "initial": [300], "excluded": [], "cost_unit": "J",
            "plans": {
                "pulse": {"samples": [{"power": 16}, {"power": 0}], "cost": 8},
                "level": {"samples": [{"power": 8}, {"power": 8}], "cost": 8},
            },
            "expected_scenario_ids": ["cool", "warm"],
            "scenarios": {
                "warm": [{"ambient": 302}, {"ambient": 302}],
                "cool": [{"ambient": 298}, {"ambient": 298}],
            },
        })
        self.assertEqual(prepared["policy"], {
            "state_names": ["temperature"], "dt_s": 0.5,
            "windows": [
                {"id": "temperature", "state": "temperature", "index": 0, "unit": "K",
                 "start_step": 0, "end_step": 2, "max": 301},
                {"id": "terminal", "state": "temperature", "index": 0, "unit": "K",
                 "start_step": 2, "end_step": 2, "min": 300},
            ],
        })

    def test_half_life_and_signed_heat_balance(self):
        inputs = completed()
        self.assertTrue(heat["check"](inputs, {}))
        ledger = heat["account"](inputs, {})
        energy = 64 * log(2)
        self.assertEqual(ledger["energy_J"], {"level": energy, "pulse": energy})
        self.assertEqual(len(ledger["balances"]), 4)
        stored = {("pulse", "cool"): 4, ("pulse", "warm"): 28,
                  ("level", "cool"): 12, ("level", "warm"): 36}
        for row in ledger["balances"]:
            change = stored[row["plan"], row["scenario"]]
            self.assertEqual(row["supplied_J"], energy)
            self.assertAlmostEqual(row["stored_delta_J"], change)
            self.assertAlmostEqual(row["loss_to_ambient_J"], energy - change)
            self.assertAlmostEqual(row["residual_J"], 0)

    def test_account_pass_does_not_override_a_failed_business_result(self):
        data = completed()
        # Each plan exceeds the 301 K cap, despite correct thermal calculations.
        for row in data["result"]["rows"]:
            row["report"]["verdict"] = "fail"
        data["result"]["decision"]["verdict"] = "fail"
        original = deepcopy(data)
        ledger = heat["account"](data, {})
        self.assertEqual(ledger["verdict"], "pass")
        self.assertEqual(ledger["status"], "complete")
        self.assertNotIn("conditions", ledger)
        self.assertEqual(ledger["model_scope"], data["result"]["rows"][0]["trajectory"]["conditions"])
        self.assertEqual(ledger["model_scope"], data["result"]["rows"][0]["report"]["conditions"])
        self.assertEqual(data["result"]["rows"][0]["report"]["physical_applicability"], "unknown")
        self.assertEqual(data, original)

    def test_trajectory_not_just_terminal_and_energy(self):
        data = completed()
        data["result"]["rows"][0]["trajectory"]["states"][1][0] += 0.01
        self.assertFalse(heat["check"](data, {}))
        with self.assertRaises(ValueError):
            heat["account"](data, {})

    def test_insulated_limit(self):
        data = completed()
        data["model"].update(G_W_per_K=0, dt_s=0.5)
        data["result"]["decision"]["costs"] = {"level": 8, "pulse": 8}
        for row in data["result"]["rows"]:
            middle = 300.5 if row["plan"] == "level" else 301
            row["trajectory"].update(dt_s=0.5, states=[[300], [middle], [301]])
        self.assertTrue(heat["check"](data, {}))
        for balance in heat["account"](data, {})["balances"]:
            self.assertEqual(balance["loss_to_ambient_J"], 0)
            self.assertEqual(balance["stored_delta_J"], 8)

    def test_absent_scenarios_do_not_erase_plan_costs(self):
        for missing in (["cool"], ["warm", "cool"]):
            with self.subTest(missing=missing):
                data = completed()
                for name in missing:
                    del data["scenarios"][name]
                result = data["result"]
                result["rows"] = [r for r in result["rows"] if r["scenario"] not in missing]
                result["decision"].update(status="incomplete", missing_scenario_ids=missing)
                raw = {k: v for k, v in data.items() if k != "result"}
                study = heat["prepare"](raw, {})["study"]
                self.assertEqual(study["expected_scenario_ids"], ["cool", "warm"])
                self.assertEqual(study["scenarios"].keys(), data["scenarios"].keys())
                self.assertTrue(heat["check"](data, {}))
                ledger = heat["account"](data, {})
                self.assertEqual(ledger["verdict"], "pass")
                self.assertEqual(ledger["status"], "incomplete")
                self.assertCountEqual(ledger["missing_scenario_ids"], missing)
                self.assertEqual(ledger["energy_J"], result["decision"]["costs"])
                self.assertEqual(len(ledger["balances"]), len(result["rows"]))
                for change in ({"status": "complete"}, {"missing_scenario_ids": []},
                               {"missing_scenario_ids": ["cool", "cool"]}, {"costs": {}}):
                    wrong = deepcopy(data)
                    wrong["result"]["decision"].update(change)
                    self.assertFalse(heat["check"](wrong, {}))

    def test_passive_heat_gain_from_a_warmer_environment(self):
        data = completed()
        data["plans"] = {"idle": {"power_W": [0, 0]}}
        data["scenarios"] = {"warm": {"ambient_temperature_K": 302}}
        data["expected_scenario_ids"] = ["warm"]
        row = data["result"]["rows"][0]
        row.update(plan="idle", scenario="warm")
        row["trajectory"]["states"] = [[300], [301], [301.5]]
        data["result"].update(rows=[row], decision={"costs": {"idle": 0}})
        self.assertTrue(heat["check"](data, {}))
        balance, = heat["account"](data, {})["balances"]
        self.assertEqual(balance["stored_delta_J"], 12)
        self.assertAlmostEqual(balance["loss_to_ambient_J"], -12)
        self.assertAlmostEqual(balance["residual_J"], 0)

    def test_domain_rejects_unsupported_physics_units_and_incomplete_declarations(self):
        for path, changes in (
            ((), {"radiation": True}),
            (("model",), {"radiative_emissivity": 0.89}),
            (("model",), {"G_W_per_K": -1}),
            (("model",), {"Cth_J_per_K": 0}),
            (("model",), {"Cth_J_per_K": nan}),
            (("model",), {"initial_temperature_K": -1}),
            (("model",), {"dt_s": 0}),
            (("model",), {"steps": 2.0}),
            (("model",), {"steps": True}),
            (("plans", "level"), {"power_W": [1]}),
            (("plans", "level"), {"power_W": [-1, 2]}),
            (("plans", "level"), {"power_W": [False, 2]}),
            (("plans", "level"), {"power_W": [inf, 2]}),
            (("plans", "level"), {"power_kW": [1, 2]}),
            (("scenarios",), {"extra": {"ambient_temperature_K": 298}}),
            (("scenarios", "cool"), {"ambient_temperature_K": [296, 297]}),
            (("scenarios", "cool"), {"ambient_temperature_K": -1}),
            (("constraints",), {"max_sample_temperature_K": "301"}),
            (("constraints",), {"min_terminal_temperature_K": nan}),
            ((), {"expected_scenario_ids": ["warm", "cool", "warm"]}),
            ((), {"plans": {}}),
        ):
            with self.subTest(path=path, changes=changes):
                data = completed()
                node = data
                for key in path:
                    node = node[key]
                node.update(changes)
                self.assertFalse(heat["check"](data, {}))
                del data["result"]
                with self.assertRaises(ValueError):
                    heat["prepare"](data, {})
        with self.assertRaises(ValueError):
            heat["prepare"](example(), {"radiation": True})

    def test_reject_mismatched_rows_units_costs_and_limit_coordinates(self):
        row = ("rows", 0)
        trace = (*row, "trajectory")
        report = (*row, "report")
        for path, changes in (
            (("decision",), {"cost_unit": "kWh"}),
            (("decision",), {"missing_scenario_ids": ["warm"]}),
            (("decision",), {"status": "incomplete"}),
            (("decision", "costs"), {"pulse": 16}),
            (("decision", "costs"), {"unknown": 5}),
            (("decision", "costs"), {"level": nan}),
            (row, {"plan": "level"}),
            (row, {"scenario": "absent"}),
            (trace, {"state_units": ["C"]}),
            (trace, {"channel_units": {"power": "kW", "ambient": "K"}}),
            (trace, {"hold": "linear"}),
            (trace, {"dt_s": 4}),
            (trace, {"states": [[300], [303]]}),
            (trace, {"states": [[300], [nan], [300.5]]}),
            (trace, {"conditions": []}),
            (report, {"conditions": []}),
            (report, {"physical_applicability": "pass"}),
            ((*report, "windows", 0), {"unit": "C"}),
            ((*report, "windows", 0), {"max": 310}),
            ((*report, "windows", 0), {"start_step": 1}),
            ((*report, "windows", 1), {"index": False}),
            ((*report, "windows", 1), {"min": 290}),
            ((*report, "windows", 1), {"max": 315}),
            ((*report, "windows", 1), {"start_step": 0}),
        ):
            with self.subTest(path=path, changes=changes):
                inputs = completed()
                target = inputs["result"]
                for key in path:
                    target = target[key]
                target.update(changes)
                self.assertFalse(heat["check"](inputs, {}))
                with self.assertRaises(ValueError):
                    heat["account"](inputs, {})

    def test_swapped_or_duplicated_runs_are_not_evidence_of_coverage(self):
        data = completed()
        rows = data["result"]["rows"]
        rows[0]["plan"], rows[1]["plan"] = rows[1]["plan"], rows[0]["plan"]
        self.assertFalse(heat["check"](data, {}))
        data = completed()
        rows = data["result"]["rows"]
        rows[-1] = deepcopy(rows[0])
        self.assertFalse(heat["check"](data, {}))
        rows.pop()
        self.assertFalse(heat["check"](data, {}))

    def test_incomplete_output_cannot_invent_coverage_or_omit_every_cost(self):
        data = completed()
        del data["scenarios"]["warm"]
        data["result"]["decision"].update(status="incomplete", missing_scenario_ids=["warm"])
        self.assertFalse(heat["check"](data, {}))
        del data["result"]["rows"][2:]
        self.assertTrue(heat["check"](data, {}))
        del data["result"]["decision"]["costs"]["level"]
        self.assertFalse(heat["check"](data, {}))
        del data["result"]["decision"]["costs"]
        self.assertFalse(heat["check"](data, {}))
        with self.assertRaises(ValueError):
            heat["account"](data, {})


if __name__ == "__main__":
    unittest.main()
