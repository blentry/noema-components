import hashlib
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PythonProcessRunnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.run_module = load("run")
        cls.check_module = load("check")
        cls.oracle_module = load("oracle")

    def test_pinned_child_process_matches_fixed_reference(self):
        case = json.loads((ROOT / "cases.json").read_text())[0]
        output = self.run_module.run(
            {"request": case["request"]},
            {
                **case["parameters"],
                "entry_source": (ROOT / "resources/entry.py").read_bytes(),
                "entry_source_digest": "sha256:5c0242d211e77c4081e1e0eda11653db67924241c19db925a39592dc8dc8d198",
                "resources": {},
            },
        )
        self.assertEqual(output["result"]["result"], case["expected"])
        request = {**case["request"], "expected_result": case["expected"]}
        envelope = {"request": request, "result": output["result"]}
        self.assertTrue(self.check_module.check(envelope, {}))
        self.assertTrue(
            self.oracle_module.check(
                envelope,
                {
                    "reference": case["expected"],
                    "inputs": {"request": case["request"]},
                },
            )
        )

    def test_unknown_package_fails_before_running_entry(self):
        case = json.loads((ROOT / "cases.json").read_text())[0]
        request = case["request"]
        with self.assertRaisesRegex(RuntimeError, "no-such-noema-package"):
            self.run_module.run(
                {"request": request},
                {
                    "python_executable": case["parameters"]["python_executable"],
                    "entry_file": case["parameters"]["entry_file"],
                    "entry_source": (ROOT / "resources/entry.py").read_bytes(),
                    "entry_source_digest": "sha256:5c0242d211e77c4081e1e0eda11653db67924241c19db925a39592dc8dc8d198",
                    "function": case["parameters"]["function"],
                    "packages": {"no-such-noema-package": "0"},
                    "tools": {},
                    "resources": {},
                },
            )

    def test_invocation_request_overrides_component_defaults_with_new_pins(self):
        case = json.loads((ROOT / "cases.json").read_text())[0]
        source = b"def run(inputs, parameters):\n    return {'value': inputs['request']['value'] * 9}\n"
        source_digest = "sha256:" + hashlib.sha256(source).hexdigest()
        invocation = {
            "request": {"value": 7},
            "child_inputs": {"request": {"value": 7}},
            "component_parameters": {},
            "expected_python_version": "3.12.3",
            "expected_packages": {},
            "expected_result": {"value": 63},
            "python_executable": case["parameters"]["python_executable"],
            "entry_file": "resources/alternate.py",
            "entry_source": source,
            "entry_source_digest": source_digest,
            "function": "run",
            "packages": {},
            "resources": {},
            "resource_digests": {},
            "tools": {},
        }
        output = self.run_module.run(
            {"request": invocation},
            {
                "python_executable": "/missing/default/python",
                "entry_file": "resources/entry.py",
                "entry_source": (ROOT / "resources/entry.py").read_bytes(),
                "entry_source_digest": "sha256:5c0242d211e77c4081e1e0eda11653db67924241c19db925a39592dc8dc8d198",
                "function": "run",
                "packages": {"unused-default-package": "0"},
                "resources": {"resources/default.py": b"raise AssertionError()"},
                "resource_digests": {"resources/default.py": "not-the-request-digest"},
                "tools": {},
            },
        )
        self.assertEqual(output["result"]["result"], {"value": 63})


if __name__ == "__main__":
    unittest.main()
