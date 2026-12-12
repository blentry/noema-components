"""Reproducible integration tests from ECG acquisition through event scoring."""

import json
import importlib.util
import unittest
from pathlib import Path

import check as independent_check
import oracle
from run import run

_ACQUISITION_PATH = Path(__file__).resolve().parent.parent / "mit-bih-ecg-playback" / "run.py"
_ACQUISITION_SPEC = importlib.util.spec_from_file_location("ecg_acquisition_component", _ACQUISITION_PATH)
_ACQUISITION_MODULE = importlib.util.module_from_spec(_ACQUISITION_SPEC)
_ACQUISITION_SPEC.loader.exec_module(_ACQUISITION_MODULE)


def _integrated_run(case_request):
    acquisition = _ACQUISITION_MODULE.run({"request": case_request["acquisition"]}, {})["result"]
    chain_request = {**case_request["signal_chain"], "acquired_segment": acquisition}
    outputs = {"request": chain_request, **run({"request": chain_request}, {})}
    return outputs


class EcgSignalChainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open("cases.json", encoding="utf-8") as cases_file:
            cls.cases = json.load(cases_file)

    def test_full_chain_against_frozen_cases(self):
        for case in self.cases:
            with self.subTest(case=case["id"]):
                outputs = _integrated_run(case["request"])
                self.assertTrue(independent_check.check(outputs, {}))
                self.assertTrue(
                    oracle.check(
                        outputs,
                        {
                            "reference": case["expected"],
                            "inputs": {"request": outputs["request"]},
                            "scope": "independently calculated terminal ECG events and annotation comparison",
                            "atol": case["atol"],
                            "rtol": case["rtol"],
                        },
                    )
                )

    def test_independent_checker_rejects_changed_event_count(self):
        case = self.cases[0]
        outputs = _integrated_run(case["request"])
        outputs["result"]["false_positives"] += 1
        self.assertFalse(independent_check.check(outputs, {}))

    def test_record_boundary_is_enforced(self):
        with self.assertRaises(ValueError):
            _integrated_run(
                {
                    "acquisition": {"record": "100", "start_sample": 646399, "sample_count": 3602},
                    "signal_chain": {"start_sample": 649999, "sample_count": 2, "match_tolerance_ms": 80},
                }
            )


if __name__ == "__main__":
    unittest.main()
