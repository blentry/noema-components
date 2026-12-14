"""Real upstream calls, fixed references and deliberately corrupted evidence."""

from __future__ import annotations

import importlib.util
import io
import json
import math
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "storage_grid_integration", ROOT / "tests/run_integration.py"
)
INTEGRATION = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(INTEGRATION)


class StorageInverterGridIntegrationTests(unittest.TestCase):
    def test_dispatch_uses_the_actual_feeder_profile_and_not_settlement(self):
        case = json.loads((ROOT / "cases.json").read_text())[1]
        supply = {"request": case["request"], **case["inputs"]}
        feeder = supply["feeder"]
        self.assertEqual(set(feeder), {"network", "clock_s", "storage_bus"})
        self.assertEqual(supply["dispatch_prices"]["buy_price_per_kwh"], [1, 100, 20])
        feeder["network"]["loads"][0]["p_mw"] = [0.002, 0.001, -0.001]
        prepare = INTEGRATION._load_component(ROOT.name, "prepare")
        schedule = prepare.battery(supply, {})["request"]
        self.assertEqual(schedule["load_kw"], [2, 1, 0])
        self.assertEqual(schedule["generation_kw"], [0, 0, 1])
        self.assertEqual(schedule["buy_price_per_kwh"], [1, 100, 20])
        supply["dispatch_prices"]["clock_s"][1] = 900
        with self.assertRaises(ValueError):
            prepare.battery(supply, {})

    def test_dispatch_inverter_powerflow_and_sign_failures(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT / "tests") as directory:
            with (
                patch.dict(os.environ, EARTH_EVIDENCE_DIR=directory),
                redirect_stdout(io.StringIO()),
            ):
                artifact = INTEGRATION.main()
            self.assertTrue(Path(artifact["evidence_path"]).is_file())
        self.assertTrue(
            math.isclose(artifact["dispatch"]["battery_p_kw"][0], -2.0, abs_tol=1e-8)
        )
        self.assertTrue(
            math.isclose(artifact["dispatch"]["battery_p_kw"][1], 1.62, abs_tol=1e-8)
        )
        self.assertTrue(artifact["active_sign_error_rejected"])
        self.assertTrue(artifact["reactive_sign_error_rejected"])


class CompositionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        load = INTEGRATION._load_component
        cls.prepare = load(ROOT.name, "prepare")
        cls.integrate = load(ROOT.name, "run")
        cls.checker = load(ROOT.name, "check")
        cls.oracle = load(ROOT.name, "oracle")
        cls.cases = json.loads((ROOT / "cases.json").read_text(encoding="utf-8"))
        cls.upstream = [
            (load(name, "run"), load(name, "check"))
            for name in (
                "battery-dispatch",
                "inverter-capability-limit",
                "ac-grid-storage-power-flow",
            )
        ]
        cls.runs = {}
        for case in cls.cases:
            supplied = {"request": case["request"], **case["inputs"]}
            inputs = deepcopy(supplied)
            for (runner, validator), prepare, key in zip(
                cls.upstream,
                (cls.prepare.battery, cls.prepare.inverter, cls.prepare.network),
                ("dispatch", "inverter", "network"),
                strict=True,
            ):
                request = prepare(inputs, {})
                outputs = runner.run(request, {})
                if not validator.check({**request, **outputs}, {}):
                    raise AssertionError(f"{case['id']} failed upstream {key} check")
                inputs[key] = outputs["result"]
            evidence = {**deepcopy(supplied), **cls.integrate.run(inputs, {})}
            parameters = {
                "reference": case["expected"],
                "inputs": supplied,
                "scope": ROOT.name,
                "atol": case["atol"],
                "rtol": case["rtol"],
            }
            cls.runs[case["id"]] = (inputs, evidence, parameters)

    def test_independent_equations_and_fixed_cases(self):
        for name, (_, evidence, parameters) in self.runs.items():
            with self.subTest(case=name):
                self.assertTrue(self.checker.check(evidence, {}))
                self.assertTrue(self.oracle.check(evidence, parameters))
                self.assertEqual(evidence["request"], parameters["inputs"]["request"])
                self.assertEqual(
                    evidence["result"]["status"], parameters["reference"]["status"]
                )

    def test_meter_follows_delivered_power_and_losses_not_dispatch(self):
        _, evidence, _ = self.runs["half-hour-delay-capability-energy-guard"]
        result = evidence["result"]
        self.assertAlmostEqual(result["dispatch"]["net_cost"], -12.5)
        trace = result["exchange"]
        self.assertEqual(trace["clock_s"], [0, 1800, 3600, 5400])
        self.assertEqual(result["tariff"]["clock_s"], trace["clock_s"])
        self.assertEqual(result["tariff"]["buy_price_per_kwh"], [1, 100, 20])
        for actual, reference in zip(
            trace["grid_p_mw"],
            [0.001000003438, 0.002500031372, -0.000199995107],
            strict=True,
        ):
            self.assertAlmostEqual(actual, reference, delta=1e-10)

    def test_re_solved_ac_sign_reversals_are_rejected(self):
        original, _, parameters = self.runs["two-interval-dispatch-inverter-network"]
        runner, validator = self.upstream[-1]
        for key in ("battery_p_kw", "battery_q_kvar"):
            with self.subTest(key=key):
                inputs = deepcopy(original)
                ac = self.prepare.network(inputs, {})
                schedule = ac["request"]["storage_schedule"]
                schedule[key] = [-value for value in schedule[key]]
                outputs = runner.run(ac, {})
                self.assertTrue(validator.check({**ac, **outputs}, {}))
                inputs["network"] = outputs["result"]
                evidence = {**parameters["inputs"], **self.integrate.run(inputs, {})}
                self.assertFalse(self.checker.check(evidence, {}))
                self.assertFalse(self.oracle.check(evidence, parameters))

    def test_trace_mutations(self):
        mutations = {
            "two-interval-dispatch-inverter-network": [
                (("clock_s", 1), 60),
                (("dispatch", "soc_kwh", 1), 2),
                (("dispatch", "net_cost"), 0),
                (("dispatch", "battery_p_kw", 0), 2),
                (("inverter", "battery_q_kvar", 0), -25),
                (("network", "snapshots", 0, "storage_p_mw"), -2),
                (("network", "snapshots", 0, "grid_q_mvar"), 0),
                (("network", "snapshots", 1, "bus_vm_pu", "load-bus"), 1),
                (("network", "snapshots", 1, "line_loading_percent", "feeder"), 105),
                (("network", "snapshots", 0, "snapshot"), 1),
                (("temperature_c", 1), float("nan")),
                (("limits", "voltage"), 1),
            ],
            "half-hour-delay-capability-energy-guard": [
                (("exchange", "grid_p_mw", 1), 0.0025),
                (("exchange", "mode"), "disabled"),
                (("tariff", "buy_price_per_kwh", 0), 0),
                (("controller", 0, "source_step"), 0),
                (("soc_kwh", 2), 0.8),
                (("inverter", "battery_q_kvar", 0), 3),
                (("inverter", "active_power_curtailed_kw", 0), 0),
                (("loss_kw", 1), 0),
                (("temperature_c", 2), 20),
            ],
            "sensor-loss-latches": [
                (("controller", 1, "fault"), "none"),
                (("controller", 2, "trip"), "none"),
                (("limits", "terminal_soc"), True),
                (("status",), "pass"),
            ],
            "sampled-overtemperature-trip": [
                (("limits", "temperature"), True),
                (("operating_window", 0), True),
                (("controller", 1, "source_step"), 1),
                (("temperature_c", 2), 20),
            ],
        }
        for name, changes in mutations.items():
            _, evidence, parameters = self.runs[name]
            for path, value in changes:
                with self.subTest(case=name, path=path):
                    corrupted = deepcopy(evidence)
                    item = corrupted["result"]
                    for key in path[:-1]:
                        item = item[key]
                    item[path[-1]] = value
                    self.assertFalse(self.checker.check(corrupted, {}))
                    self.assertFalse(self.oracle.check(corrupted, parameters))

    def test_invalid_interfaces_and_oracle_scope(self):
        _, evidence, parameters = self.runs["half-hour-delay-capability-energy-guard"]
        for section, key, value in (
            ("controller", "sample_period_s", 3600),
            ("controller", "delay_steps", 0.5),
            ("thermal", "capacity_kwh_per_k", 0),
            ("thermal", "ambient_c", [20]),
        ):
            with self.subTest(field=key):
                changed = deepcopy(evidence)
                changed["request"][section][key] = value
                with self.assertRaises(ValueError):
                    self.prepare.battery(changed, {})
                self.assertFalse(self.checker.check(changed, {}))
                self.assertFalse(self.oracle.check(changed, parameters))
        for override in ({"scope": "other"}, {"reference": {}}, {"atol": float("inf")}):
            self.assertFalse(self.oracle.check(evidence, parameters | override))

    def test_feeder_limits_reject_an_otherwise_converged_solution(self):
        inputs = deepcopy(self.runs["two-interval-dispatch-inverter-network"][0])
        net = inputs["feeder"]["network"]
        net["buses"][1]["max_vm_pu"] = 1.0
        net["lines"][0]["max_i_ka"] = 0.001
        ac = self.prepare.network(inputs, {})
        inputs["network"] = self.upstream[-1][0].run(ac, {})["result"]
        evidence = {**inputs, **self.integrate.run(inputs, {})}
        result = evidence["result"]
        self.assertTrue(self.checker.check(evidence, {}))
        self.assertFalse(result["limits"]["voltage"])
        self.assertFalse(result["limits"]["line_loading"])
        self.assertEqual(result["status"], "rejected")


if __name__ == "__main__":
    unittest.main()
