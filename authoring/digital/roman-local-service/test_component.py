import base64
import importlib.util
import json
import pathlib
import unittest
from unittest.mock import patch

HERE = pathlib.Path(__file__).parent


def load(name, directory=HERE):
    spec = importlib.util.spec_from_file_location(name, directory / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


run, check, oracle = load("run"), load("check"), load("oracle")
prepare = load("prepare")
CASE = json.loads((HERE / "cases.json").read_text())[0]


class LocalServiceTests(unittest.TestCase):
    def test_offline_install_upgrade_and_restore(self):
        request = CASE["request"]
        outputs = run.run({"request": request}, {})
        outputs["request"] = request
        params = {"inputs": {"request": request}, "reference": CASE["expected"]}
        self.assertEqual(outputs["result"]["initial_version"], "1.0.0")
        self.assertEqual(outputs["result"]["upgraded_version"], "2.0.0")
        self.assertEqual(outputs["result"]["restored_version"], "1.0.0")
        self.assertTrue(check.check(outputs, params))
        self.assertTrue(oracle.check(outputs, params))

    def test_rejects_other_probe(self):
        for function in (run.run, prepare.previous, prepare.candidate):
            with self.subTest(function=function), self.assertRaises(ValueError):
                function({"request": {"roman": "I", "number": 1}}, {})


class BuiltWheelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        builder = load("run", HERE.parent / "roman-wheel")
        cls.inputs = {"request": CASE["request"]}
        for role, function in (("previous", prepare.previous), ("candidate", prepare.candidate)):
            wheel_request = function(cls.inputs, {})
            cls.inputs[role] = builder.run(wheel_request, {})["result"]

    def test_installs_both_builds_without_local_wheels(self):
        with patch.object(run, "RES", HERE / "absent-wheelhouse"):
            outputs = run.run(self.inputs, {})
        outputs["request"] = CASE["request"]
        params = {"inputs": {"request": CASE["request"]}, "reference": CASE["expected"]}
        self.assertTrue(check.check(outputs, params))
        self.assertTrue(oracle.check(outputs, params))

    def test_rejects_swapped_builds(self):
        swapped = dict(self.inputs, previous=self.inputs["candidate"], candidate=self.inputs["previous"])
        with self.assertRaisesRegex(ValueError, "previous"):
            run.run(swapped, {})

    def test_rejects_corrupt_bytes_despite_correct_metadata(self):
        for role in ("previous", "candidate"):
            result = self.inputs[role]
            data = bytearray(base64.b64decode(result["wheel_base64"]))
            data[0] ^= 1
            damaged = dict(result, wheel_base64=base64.b64encode(data).decode())
            with self.subTest(role=role), self.assertRaisesRegex(ValueError, "digest mismatch"):
                run.run({**self.inputs, role: damaged}, {})

    def test_rejects_partial_build_pair(self):
        for role in ("previous", "candidate"):
            with self.subTest(role=role), self.assertRaisesRegex(ValueError, "both"):
                run.run({"request": CASE["request"], role: self.inputs[role]}, {})


if __name__ == "__main__":
    unittest.main()
