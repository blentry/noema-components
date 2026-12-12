"""Run with python3 -B -m unittest discover -s tests in industrial-device/."""

import json
import unittest
from copy import deepcopy
from pathlib import Path
from runpy import run_path

ROOT = Path(__file__).resolve().parents[1]
RTL = ROOT.parents[1] / "electronics" / "dual-pump-interlock"
CASES = json.loads((ROOT / "cases.json").read_text(encoding="utf-8"))
prepare = run_path(str(ROOT / "prepare.py"))["run"]
simulate = run_path(str(ROOT / "run.py"))["run"]
check = run_path(str(ROOT / "check.py"))["check"]
oracle = run_path(str(ROOT / "oracle.py"))["check"]
reference_plant = run_path(str(ROOT / "tests" / "reference.py"))["plant"]


def parameters(case):
    return {
        "inputs": {"request": case["request"]},
        "scope": case["id"], "reference": case["expected"],
        "atol": case["atol"], "rtol": case["rtol"],
    }


class DeviceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vectors = prepare({"request": CASES[0]["request"]}, {})
        rtl = run_path(str(RTL / "run.py"))["run"](cls.vectors, {})
        if not run_path(str(RTL / "check.py"))["check"]({**cls.vectors, **rtl}, {}):
            raise AssertionError("Upstream implementation failed its own check")
        cls.upstream = rtl["result"]

    def outputs(self, request):
        data = {"request": request, "upstream": self.upstream}
        return {"request": request, **simulate(data, {})}

    def test_all_fixed_cases_and_corrupted_oracles(self):
        truth = json.loads((RTL / "cases.json").read_text(encoding="utf-8"))[0]
        self.assertEqual(self.vectors["request"], truth["request"])
        self.assertEqual(self.upstream["observations"], truth["expected"]["observations"])
        for case in CASES:
            with self.subTest(case=case["id"]):
                self.assertEqual(prepare({"request": case["request"]}, {}), self.vectors)
                outputs = self.outputs(case["request"])
                self.assertTrue(check(outputs, {}))
                self.assertTrue(oracle(outputs, parameters(case)))
                altered = deepcopy(parameters(case))
                altered["reference"]["plant"][0]["supply_j"][0] += 1
                self.assertFalse(oracle(outputs, altered))

    def test_reference_reintegration_on_a_finer_grid(self):
        for case in CASES:
            with self.subTest(case=case["id"]):
                commands = [s["pump_command"] for s in case["expected"]["control"]]
                refined = reference_plant(case["request"], commands, subdivisions=2048)
                result = {**case["expected"], "plant": refined}
                self.assertTrue(oracle({"request": case["request"], "result": result}, parameters(case)))

    def test_commands_really_drive_the_plant(self):
        case = CASES[0]
        upstream = deepcopy(self.upstream)
        row = case["expected"]["control"][0]["vector"]
        upstream["observations"][row]["pump_command"] = 0
        request = case["request"]
        outputs = {"request": request, **simulate({"request": request, "upstream": upstream}, {})}
        self.assertEqual(outputs["result"]["plant"][0]["speed_rad_s"], [0.0, 0.0])
        self.assertEqual(outputs["result"]["plant"][0]["pumped_l"], [0.0, 0.0])
        self.assertFalse(check(outputs, {}))
        self.assertFalse(oracle(outputs, parameters(case)))

    def test_mutated_evidence_fails_both_checks(self):
        mutations = [
            (0, ("interlock", "commands_sha256"), "0" * 64),
            (0, ("control", 0, "vector"), 0),
            (0, ("plant", 2, "speed_rad_s", 0), 0.0),
            (0, ("plant", 2, "supply_j", 0), 1.0),
            (0, ("plant", 3, "pumped_l", 1), -0.01),
            (0, ("plant", 0, "tank_l"), float("nan")),
            (1, ("control", 1, "sensor_l"), 0.75),
            (1, ("control", 2, "safety_ok"), True),
            (1, ("control", 4, "pump_command"), 2),
            (1, ("control", 6, "alarms"), []),
            (1, ("telemetry", "missing"), []),
            (1, ("telemetry", "packets", 2, "seq"), 2),
            (1, ("telemetry", "packets", 1, "at_ms"), 250),
            (1, ("assessment", "integration"), "pass"),
            (2, ("control", 0, "pump_command"), True),
            (2, ("control", 1, "thermal_mask"), 0),
            (2, ("plant", 1, "winding_c", 1), 20.0),
            (3, ("plant", 0, "spill_l"), 0.0),
            (3, ("plant", 1, "unserved_l"), 0.0),
            (3, ("assessment", "tank"), "pass"),
        ]
        for index, path, replacement in mutations:
            with self.subTest(path=path):
                case = CASES[index]
                outputs = self.outputs(case["request"])
                target = outputs["result"]
                for part in path[:-1]:
                    target = target[part]
                target[path[-1]] = replacement
                self.assertFalse(check(outputs, {}))
                self.assertFalse(oracle(outputs, parameters(case)))

    def test_invalid_samples_and_physical_inputs(self):
        for key, value in (
            ("sample_ms", False), ("telemetry_ms", 750), ("trip_c", 20),
            ("start_l", 0.25), ("initial_l", -1), ("scans", []),
            ("scans", [{"draw_l_s": 0, "pump_fault": 4}]),
            ("scans", [{"draw_l_s": 0, "manual_request": True}]),
            ("scans", [{"draw_l_s": 0, "sensor": "bad"}]),
            ("scans", [{"draw_l_s": 0, "controller": "bad"}]),
            ("scans", [{"draw_l_s": 0}, {"draw_l_s": 0, "drop_packet": True}]),
            ("scans", [{"draw_l_s": float("inf")}]),
            ("motor", {**CASES[0]["request"]["motor"], "inertia_kg_m2": 0}),
            ("motor", {**CASES[0]["request"]["motor"], "cooling_w_per_k": -1}),
        ):
            with self.subTest(key=key, value=value):
                request = {**CASES[0]["request"], key: value}
                with self.assertRaises(ValueError):
                    self.outputs(request)
                self.assertFalse(check({"request": request, "result": CASES[0]["expected"]}, {}))

    def test_incomplete_implementation_and_timing_are_rejected(self):
        report = self.upstream["implementation"]
        for upstream in (
            None, {"observations": self.upstream["observations"]},
            {**self.upstream, "observations": self.upstream["observations"][:-1]},
            {**self.upstream, "implementation": {**report, "physical_route_status": "failed"}},
            {**self.upstream, "implementation": {**report, "bitstream_sha256": "a" * 64}},
            {**self.upstream, "implementation": {**report, "max_async_path_delay_ns": 500_000_000}},
        ):
            with self.assertRaises(ValueError):
                simulate({"request": CASES[0]["request"], "upstream": upstream}, {})

    def test_oracle_rejects_wrong_scope_inputs_and_tolerance(self):
        case = CASES[0]
        outputs = self.outputs(case["request"])
        for key, value in (("scope", ""), ("inputs", {"request": CASES[1]["request"]}),
                           ("reference", {}), ("atol", float("inf")), ("rtol", -1)):
            self.assertFalse(oracle(outputs, {**parameters(case), key: value}))


if __name__ == "__main__":
    unittest.main()
