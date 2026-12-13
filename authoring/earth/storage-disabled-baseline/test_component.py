"""Exercise the real AC solver with a zero-P, zero-Q counterfactual."""

import json
import runpy
import unittest
from copy import deepcopy
from pathlib import Path

HERE = Path(__file__).resolve().parent


class DisabledBaselineTests(unittest.TestCase):
    def test_remove_both_injections_keep_load_and_losses(self):
        request = json.loads((HERE.parent / "storage-inverter-grid/cases.json").read_text())[1][
            "request"
        ]
        prepare = runpy.run_path(str(HERE / "prepare.py"))["run"]
        run = runpy.run_path(str(HERE / "run.py"))["run"]
        check = runpy.run_path(str(HERE / "check.py"))["check"]
        ac = runpy.run_path(str(HERE.parent / "ac-grid-storage-power-flow/run.py"))["run"]
        original = deepcopy(request)
        ac_request = prepare({"request": request}, {})
        self.assertEqual(ac_request["request"]["network"], original["network"])
        self.assertEqual(
            ac_request["request"]["storage_schedule"],
            {"battery_p_kw": [0, 0, 0], "battery_q_kvar": [0, 0, 0]},
        )
        solved = ac(ac_request, {})["result"]
        result = run({"request": request, "network": solved}, {})["result"]
        self.assertEqual(request, original)
        self.assertTrue(check({"request": request, "result": result}, {}))
        for p in result["exchange"]["grid_p_mw"]:
            self.assertAlmostEqual(p, 0.00100000343804267, delta=1e-10)
        result["exchange"]["grid_p_mw"][1] = 0.001
        self.assertFalse(check({"request": request, "result": result}, {}))
        solved["snapshots"][0]["storage_q_mvar"] = 0.002
        with self.assertRaises(ValueError):
            run({"request": request, "network": solved}, {})
        request["controller"]["sample_period_s"] = 3600
        with self.assertRaises(ValueError):
            prepare({"request": request}, {})
