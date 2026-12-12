"""Regressions for the pinned heat-column run and independent comparison."""

import json
import os
import runpy
import unittest
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = runpy.run_path(str(ROOT / "run.py"))
check = runpy.run_path(str(ROOT / "check.py"))["check"]
compare = runpy.run_path(str(ROOT / "oracle.py"))["check"]
CASE = json.loads((ROOT / "cases.json").read_bytes())[0]


class ReaderTests(unittest.TestCase):
    def test_invalid_record_and_truncated_output(self):
        columns = RUN["_read_columns"]
        with self.assertRaisesRegex(ValueError, "600 complete"):
            next(columns(b""))
        record = RUN["RECORD"]
        # A file of the right length starting at layer two must still fail.
        damaged = record.pack(6, 1, 525600, 525600, b"CONCENTRATION", 1, 1, 2, 10)
        with self.assertRaisesRegex(ValueError, "period 1, layer 1"):
            next(columns(damaged * 72000))

    def test_solver_pin_and_fixed_request(self):
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            RUN["_verify"](ROOT / "run.py", RUN["MF6_SHA256"])
        with self.assertRaises(ValueError):
            RUN["run"]({"request": {"fixture": "other"}}, {})


@unittest.skipUnless(
    os.getenv("MF6_EXE") or os.getenv("NOEMA_TOOL_MF6_EXE"), "set MF6_EXE"
)
class HeatColumnTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        inputs = {"request": CASE["request"]}
        cls.output = {**inputs, **RUN["run"](inputs, {})}
        cls.parameters = {
            "inputs": inputs,
            "scope": "modflow-heat-column",
            "reference": CASE["expected"],
            "atol": CASE["atol"],
            "rtol": CASE["rtol"],
        }

    def test_trajectory_and_prior_column(self):
        self.assertTrue(check(self.output, {}))
        self.assertTrue(compare(self.output, self.parameters))
        report = self.output["result"]["analytical_discrepancy"]
        self.assertIs(report["acceptance_threshold_applied"], False)
        profile = report["profile"]
        self.assertAlmostEqual(
            profile["max_abs_error_c"], 0.5764565062587685, delta=1e-8
        )
        self.assertAlmostEqual(profile["rmse_c"], 0.16327738902142494, delta=1e-8)

    def test_moving_an_interior_probe_outside_the_original_profile(self):
        damaged = deepcopy(self.output)
        row = damaged["result"]["trajectory"]["temperature_c"][305]
        row[4] += 0.5e-8
        self.assertTrue(compare(damaged, self.parameters))
        row[4] += 1e-8
        self.assertFalse(compare(damaged, self.parameters))
        row[4] = float("nan")
        self.assertFalse(check(damaged, {}))
        self.assertFalse(compare(damaged, self.parameters))

    def test_corrupt_reference_and_wrong_scope(self):
        params = deepcopy(self.parameters)
        params["reference"]["profile"]["temperature_c"][77] += 0.01
        self.assertFalse(compare(self.output, params))
        self.assertFalse(compare(self.output, dict(self.parameters, scope="other")))

    def test_mistimed_boundary_and_fabricated_diagnostics(self):
        damaged = deepcopy(self.output)
        samples = damaged["result"]["trajectory"]["temperature_c"]
        samples[1][0] = samples[2][0]
        self.assertFalse(check(damaged, {}))
        damaged = deepcopy(self.output)
        damaged["result"]["analytical_discrepancy"]["trajectory"]["rmse_c"] = 0
        self.assertFalse(check(damaged, {}))


if __name__ == "__main__":
    unittest.main()
