"""Exercise both real upstream functions and the two device checks, offline."""

import importlib.util
import json
import unittest
from copy import deepcopy
from pathlib import Path

DEVICE = Path(__file__).resolve().parents[1]
HEALTH = DEVICE.parents[1] / "health"
CHAIN = HEALTH / "mit-bih-ecg-signal-chain"
PLAYBACK = HEALTH / "mit-bih-ecg-playback"


def module(path):
    spec = importlib.util.spec_from_file_location(path.parent.name + "_" + path.stem, path)
    source = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(source)
    return source


prepare = module(DEVICE / "prepare.py")
device = module(DEVICE / "run.py")
audit = module(DEVICE / "check.py")
oracle = module(DEVICE / "oracle.py")
reference = module(DEVICE / "tests/reference.py")
cases = json.loads((DEVICE / "cases.json").read_bytes())


def parameters(case):
    return {"scope": "medical-device", "inputs": {"request": case["request"]}, "reference": case["expected"]}


def replay(request, upstream):
    return {"request": request, **device.run({"request": request, "upstream": upstream}, {})}


class DeviceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.upstream = {}
        for case in cases:
            request = case["request"]
            start = request["start_sample"]
            if start in cls.upstream:
                continue
            inputs = prepare.run({"request": request}, {})["request"]
            acquisition = {"request": inputs["acquisition"]}
            segment = module(PLAYBACK / "run.py").run(acquisition, {})
            if not module(PLAYBACK / "check.py").check(acquisition | segment, {}):
                raise AssertionError("Playback check failed")
            chain = {"request": inputs["signal_chain"] | {"acquired_segment": segment["result"]}}
            signal = module(CHAIN / "run.py").run(chain, {})
            if not module(CHAIN / "check.py").check(chain | signal, {}):
                raise AssertionError("Signal chain check failed")
            cls.upstream[start] = signal["result"]

    def test_independent_case_sources(self):
        self.assertEqual(cases, reference.cases())
        marks = reference.annotations()
        for start, (peaks, annotations) in audit.WINDOWS.items():
            self.assertEqual(peaks, reference.measurement(start)["detection_samples"])
            self.assertEqual(annotations, [i for i in marks if start <= i < start + 10800])

    def test_real_chain_and_device(self):
        for case in cases:
            with self.subTest(case=case["id"]):
                request = case["request"]
                output = replay(request, self.upstream[request["start_sample"]])
                self.assertEqual(case["expected"], output["result"])
                self.assertTrue(audit.check(output, {}))
                self.assertTrue(oracle.check(output, parameters(case)))

    def test_fault_intervals_and_negative_evidence(self):
        case = cases[1]
        output = replay(case["request"], self.upstream[65000])
        for frame, field, replacement in [
            (0, "adc_code", 1500), (2, "faults", ["missing"]), (3, "state", "ready"),
            (4, "ack_accepted", True), (5, "forwarded_samples", []),
            (6, "packet_hex", "00"), (7, "forwarded_samples", [67435]),
            (8, "ack_accepted", 0), (10, "state", "await_ack"), (12, "adc_code", 1799),
        ]:
            with self.subTest(frame=frame, field=field):
                damaged = deepcopy(output)
                damaged["result"]["frames"][frame][field] = replacement
                self.assertFalse(audit.check(damaged, {}))
                self.assertFalse(oracle.check(damaged, parameters(case)))
        for key, field, value in [
            ("measurement", "matched_count", 36), ("measurement", "absolute_error_sum_samples", 0),
            ("assessment", "integration", "pass"), ("assessment", "delivery", "pass"),
        ]:
            damaged = deepcopy(output)
            damaged["result"][key][field] = value
            self.assertFalse(audit.check(damaged, {}))
            self.assertFalse(oracle.check(damaged, parameters(case)))

    def test_case_binding_and_corrupt_reference(self):
        case = cases[0]
        output = replay(case["request"], self.upstream[3600])
        params = parameters(case)
        self.assertFalse(oracle.check(output, params | {"scope": "elsewhere"}))
        self.assertFalse(oracle.check(output, params | {"inputs": {"request": cases[3]["request"]}}))
        self.assertFalse(oracle.check(output, params | {"atol": float("nan")}))
        damaged = deepcopy(params)
        damaged["reference"]["frames"][1]["forwarded_samples"][0] += 1
        self.assertFalse(oracle.check(output, damaged | {"atol": 1000}))

    def test_invalid_requests(self):
        with self.assertRaises(ValueError):
            prepare.run({"request": {"start_sample": 0, "overrides": []}}, {})
        for edits in [
            [{"frame": -1}], [{"frame": 30}], [{"frame": True}], [{"frame": 0, "link": "duplicate"}],
            [{"frame": 2}, {"frame": 1}], [{"frame": 1}, {"frame": 1}], [{"frame": 1, "rail_mv": 5001}],
            [{"frame": 1, "rail_mv": -1}], [{"frame": 1, "rail_mv": 3.3}], [{"frame": 1, "rail_mv": True}],
            [{"frame": 1, "ack": "guest"}], [{"frame": 1, "link": "reset"}], [{"frame": 1, "state": "ready"}],
        ]:
            with self.subTest(edits=edits):
                request = {"start_sample": 3600, "overrides": edits}
                with self.assertRaises(ValueError):
                    replay(request, self.upstream[3600])
                self.assertFalse(audit.check({"request": request, "result": cases[0]["expected"]}, {}))

    def test_upstream_is_consumed_and_bound_to_window(self):
        request = cases[0]["request"]
        with self.assertRaises(ValueError):
            replay(request, self.upstream[65000])
        modified = deepcopy(self.upstream[3600])
        modified["detections"][0]["sample_index"] += 1
        with self.assertRaises(ValueError):
            replay(request, modified)
        # A coherent shift must propagate onto the wire but fail the independent audit.
        modified["detections"][0]["time_s"] = 3864 / 360
        modified["event_matches"][0].update(detection_sample=3864, time_error_ms=2000 / 360)
        shifted = replay(request, modified)
        self.assertEqual(shifted["result"]["frames"][0]["forwarded_samples"], [3864])
        self.assertFalse(audit.check(shifted, {}))
        self.assertFalse(oracle.check(shifted, parameters(cases[0])))

    def test_one_good_frame_cannot_prove_recovery(self):
        request = {"start_sample": 3600, "overrides": [{"frame": 28, "link": "drop"}, {"frame": 29, "ack": "operator"}]}
        output = replay(request, self.upstream[3600])
        self.assertTrue(audit.check(output, {}))
        self.assertEqual(output["result"]["assessment"]["recovery"], "unknown")
        self.assertEqual(output["result"]["frames"][-1]["forwarded_samples"], [])


if __name__ == "__main__":
    unittest.main()
