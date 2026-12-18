"""A small rotor and temporary local functions for the direct-code comparison."""

import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

if __package__:
    from .direct import Direct
else:
    from direct import Direct


LIBRARY = Path(__file__).resolve().parents[2]
METADATA = {"dt_s": 0.05, "hold": "zoh", "state_units": ["rad", "rad/s"]}
MODEL = {
    **METADATA,
    "A": [[0, 1], [0, -0.1]],
    "channels": [{"name": "shaft", "unit": "N m", "column": [0, 1]}],
    "conditions": ["fixed load"],
}
SEQUENCE = {
    **METADATA,
    "channel_units": {"shaft": "N m"},
    "initial": [0, 0],
    "samples": [{"shaft": torque} for torque in (1, 0, -1)],
}


class DirectTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.limits = self.root / "limits"
        self.limits.mkdir()
        (self.limits / "run.py").write_text(
            "def run(inputs, parameters):\n"
            "    assert not parameters\n"
            '    return {"report": {"samples": len(inputs["trajectory"]["states"]) - 1,\n'
            '                       "allowed": inputs["policy"]["allowed"]}}\n'
        )
        (self.limits / "check.py").write_text(
            "def check(inputs, parameters):\n"
            "    assert not parameters\n"
            '    return (inputs["report"]["samples"] + 1 == len(inputs["trajectory"]["states"])\n'
            '            and inputs["report"]["allowed"] == inputs["policy"]["allowed"])\n'
        )
        self.direct = self.open_project()

    def open_project(self):
        return Direct(LIBRARY, {"limits": self.limits}, self.root / "project")

    def test_rotor_and_limits_reopen_with_original_events(self):
        first = self.direct
        trajectory = first.trajectory(MODEL, SEQUENCE)
        self.assertEqual(trajectory["conditions"], MODEL["conditions"])
        self.assertEqual(trajectory["states"][0], SEQUENCE["initial"])
        self.assertGreater(trajectory["states"][1][1], 0)
        self.assertLess(trajectory["states"][-1][1], 0)
        policy = {"allowed": 2}
        report = first.limits(trajectory, policy)
        self.assertEqual(report, {"samples": 3, "allowed": 2})
        self.assertEqual(
            [row["step"] for row in first.events],
            [
                "held-linear-transition/run.py:run",
                "held-linear-transition/check.py:check",
                "held-sequence/propagate.py:run",
                "held-sequence/check_sequence.py:check",
                "held-sequence/check_joint.py:check",
                "limits/run.py:run",
                "limits/check.py:check",
            ],
        )

        second = self.open_project()
        self.assertEqual(second.trajectory(MODEL, SEQUENCE), trajectory)
        self.assertEqual(second.limits(trajectory, policy), report)
        for old, new in zip(first.events, second.events, strict=True):
            self.assertIs(old["reused"], False)
            self.assertIs(new["reused"], True)
            self.assertEqual(old["source_event"], old["event"])
            self.assertEqual(new["source_event"], old["event"])
            self.assertNotEqual(new["event"], old["event"])
            for key in ("program", "inputs", "result"):
                self.assertRegex(old[key], r"^sha256:[0-9a-f]{64}$")
                self.assertEqual(new[key], old[key])

    def test_sequence_change_reuses_only_transition_and_its_check(self):
        direct = self.direct
        old = direct.trajectory(MODEL, SEQUENCE)
        changed = {**SEQUENCE, "initial": [0, 1]}
        new = direct.trajectory(MODEL, changed)
        self.assertNotEqual(old, new)
        self.assertEqual(
            [e["reused"] for e in direct.events[5:]], [True, True, False, False, False]
        )
        self.assertEqual(new, direct.trajectory(MODEL, changed, source="other"))
        self.assertFalse(any(e["reused"] for e in direct.events[10:]))

    def test_failed_or_non_boolean_checks_never_release_a_report(self):
        for bad in ("False", "1", "{'passed': True}"):
            with self.subTest(result=bad):
                (self.limits / "check.py").write_text(
                    f"def check(v, p): return {bad}\n"
                )
                for _ in range(2):
                    with self.assertRaisesRegex(ValueError, "limits/check.py"):
                        self.direct.limits({"states": [[0]]}, {"allowed": 0})
                self.assertTrue(self.direct.events[-1]["reused"])

    def test_trajectory_checks_fail_closed(self):
        call = self.direct.run
        for checker in ("check.py", "check_sequence.py", "check_joint.py"):

            def perturb(
                folder,
                filename,
                function,
                values,
                parameters,
                *,
                checker=checker,
                **kwargs,
            ):
                if filename == checker:
                    values = dict(values)
                    del values["result" if checker == "check.py" else "trajectory"]
                return call(folder, filename, function, values, parameters, **kwargs)

            with (
                self.subTest(checker=checker),
                patch.object(self.direct, "run", perturb),
            ):
                with self.assertRaisesRegex(ValueError, "check failed"):
                    self.direct.trajectory(MODEL, SEQUENCE)
                self.assertTrue(
                    self.direct.events[-1]["step"].endswith(checker + ":check")
                )

    def test_published_dependency_is_verified_even_on_hit(self):
        self.direct.trajectory(MODEL, SEQUENCE)
        dependency = self.direct.transition / "resources/transition.py"
        read = Path.read_bytes

        def damaged(path):
            return b"modified" if path == dependency else read(path)

        with (
            patch.object(Path, "read_bytes", damaged),
            self.assertRaisesRegex(ValueError, "transition.py"),
        ):
            self.direct.trajectory(MODEL, SEQUENCE)

    def test_ambiguous_id_or_wrong_package_digest_is_rejected(self):
        entry = self.direct.published[self.direct.transition]
        package = (LIBRARY / entry["path"]).read_bytes()
        for entries, error in (
            ([entry, entry], "one published revision"),
            ([{**entry, "package_digest": "sha256:" + "0" * 64}], "Package digest"),
        ):
            with self.subTest(error=error):
                index = json.dumps({"entries": entries}).encode()
                with (
                    patch.object(Path, "read_bytes", side_effect=(index, package)),
                    self.assertRaisesRegex(ValueError, error),
                ):
                    self.open_project()

    def test_raised_calls_are_observed_but_never_cached(self):
        invalid = {**SEQUENCE, "dt_s": 0.5}
        for _ in range(2):
            with self.assertRaisesRegex(ValueError, "sample period"):
                self.direct.trajectory(MODEL, invalid)
        attempts = [e for e in self.direct.events if "propagate.py" in e["step"]]
        self.assertEqual(len(attempts), 2)
        self.assertFalse(any(e["reused"] for e in attempts))
        self.assertEqual(attempts[0]["result"], attempts[1]["result"])

    def test_bad_cache_checksum_truncated_entry_and_wrong_key_are_misses(self):
        def calculate():
            return self.direct.limits({"states": [[0]]}, {"allowed": 1})

        report = calculate()
        paths = {
            json.loads(p.read_bytes())["event"]: p
            for p in self.direct.cache.glob("*.json")
        }
        compute, check = (paths[row["event"]] for row in self.direct.events)
        data = json.loads(compute.read_bytes())
        data["value"]["report"]["samples"] = 100
        compute.write_text(json.dumps(data))
        check.write_bytes(b"{")
        self.assertEqual(calculate(), report)
        self.assertFalse(any(row["reused"] for row in self.direct.events))
        check.write_bytes(compute.read_bytes())
        self.assertEqual(calculate(), report)
        self.assertEqual([e["reused"] for e in self.direct.events[-2:]], [True, False])

    def test_generic_function_tracks_program_resources_parameters_source_and_runtime(
        self,
    ):
        folder = self.root / "adapter"
        folder.mkdir()
        script = folder / "adapt.py"
        resource = folder / "factor.txt"
        script.write_text(
            "from pathlib import Path\n"
            "def convert(values, parameters):\n"
            '    factor = int(Path(__file__).with_name("factor.txt").read_text())\n'
            '    return values["x"] * factor + parameters["offset"]\n'
        )
        resource.write_text("2")

        def convert(offset=1, source="fixture"):
            return self.direct.run(
                folder,
                "adapt.py",
                "convert",
                {"x": 3},
                {"offset": offset},
                source=source,
            )

        self.assertEqual(convert(), 7)
        self.assertEqual(convert(), 7)
        self.assertEqual(convert(2), 8)
        self.assertEqual(convert(source="observed"), 7)
        resource.write_text("3")
        self.assertEqual(convert(), 10)
        script.write_text(script.read_text().replace("factor +", "factor -"))
        self.assertEqual(convert(), 8)
        with patch.dict(os.environ, {"OMP_NUM_THREADS": "17"}):
            self.assertEqual(convert(), 8)
        self.assertEqual(
            [e["reused"] for e in self.direct.events],
            [False, True, False, False, False, False, False],
        )


class CompareTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cache = Path(tmp.name)
        self.direct = Direct(LIBRARY, {}, self.cache)
        self.request = {
            "boundary": "lamp only",
            "parts": ["lamp"],
            "changed": ["lamp"],
            "interfaces": [],
            "requirements": [
                {
                    "id": "P",
                    "statement": "Lamp power",
                    "acceptance": "No more than 8 W",
                    "verification_method": "meter",
                    "evidence_kind": "measurement",
                }
            ],
            "criteria": {
                "P": {"part": "lamp", "unit": "W", "objective": "min", "max": 8}
            },
            "designs": [
                {
                    "id": name,
                    "observations": {"P": {"value": w, "unit": "W", "basis": "bench"}},
                }
                for name, w in (("first", 6), ("second", 7))
            ],
        }

    def test_published_order_raw_result_and_cache_provenance(self):
        result = self.direct.compare(self.request)
        self.assertEqual(result["status"], "eligible")
        self.assertEqual(result["frontier"], ["first"])
        self.assertEqual(result["trace"]["complete_count"], 1)
        self.assertEqual(result["recheck"], ["P"])
        self.assertEqual(
            [e["step"] for e in self.direct.events],
            [
                "engineering-study/prepare.py:clarity",
                "engineering-study/prepare.py:run",
                "requirements-to-verification-matrix/run.py:run",
                "requirements-to-verification-matrix/oracle.py:check",
                "engineering-study/run.py:run",
                "engineering-study/check.py:check",
            ],
        )
        reopened = Direct(LIBRARY, {}, self.cache)
        self.assertEqual(reopened.compare(self.request), result)
        for old, new in zip(self.direct.events, reopened.events, strict=True):
            self.assertFalse(old["reused"])
            self.assertTrue(new["reused"])
            self.assertEqual(new["source_event"], old["event"])
        self.assertEqual(reopened.compare(self.request, source="other"), result)
        self.assertFalse(any(e["reused"] for e in reopened.events[6:]))

    def test_only_matrix_and_oracle_reused_after_observations_change(self):
        self.direct.compare(self.request)
        for design in self.request["designs"]:
            design["observations"]["P"]["value"] = 9
        result = self.direct.compare(self.request)
        self.assertEqual(result["status"], "rejected")
        self.assertEqual(result["frontier"], [])
        self.assertEqual(
            [e["reused"] for e in self.direct.events[6:]],
            [False, False, True, True, False, False],
        )

    def test_pending_clarification_stops_before_matrix(self):
        with self.assertRaisesRegex(ValueError, "clarification"):
            self.direct.compare({**self.request, "clarify": ["P"]})
        self.assertEqual(len(self.direct.events), 1)

    def test_original_checks_reject_corrupted_trace_or_frontier(self):
        call = self.direct.run

        def corrupt(*args, **kwargs):
            value = call(*args, **kwargs)
            if isinstance(value, dict) and "verification_matrix" in value:
                value["verification_matrix"]["rows"][0]["statement"] = "wrong"
            return value

        def wrong_frontier(*args, **kwargs):
            value = call(*args, **kwargs)
            if isinstance(value, dict) and "result" in value:
                value["result"]["frontier"] = ["second"]
            return value

        for change, check in ((corrupt, "oracle.py"), (wrong_frontier, "check.py")):
            with (
                self.subTest(check=check),
                patch.object(self.direct, "run", change),
                self.assertRaisesRegex(ValueError, check + ":check check failed"),
            ):
                self.direct.compare(self.request)

    def test_cached_comparison_still_verifies_matrix_oracle_bytes(self):
        self.direct.compare(self.request)
        read = Path.read_bytes

        def damaged(path):
            return b"modified" if path.name == "oracle.py" else read(path)

        with (
            patch.object(Path, "read_bytes", damaged),
            self.assertRaisesRegex(ValueError, "Asset digest mismatch: oracle.py"),
        ):
            self.direct.compare(self.request)

    def test_mismatched_matrix_revision_stops_before_any_call(self):
        # Represent a different, internally valid copy of the matrix package.
        import hashlib

        entry = next(
            e
            for e in self.direct.entries
            if e["id"] == "urn:noema:component:requirements-to-verification-matrix"
        )
        package = LIBRARY / entry["path"]
        definition = json.loads(package.read_bytes())
        definition.pop("revision")
        assets = definition.pop("assets")
        definition["title"] = "Alternative matrix"
        content = json.dumps(
            {"definition": definition, "assets": assets},
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode()
        entry["revision"] = "sha256:" + hashlib.sha256(content).hexdigest()
        raw = json.dumps(
            {**definition, "assets": assets, "revision": entry["revision"]}
        ).encode()
        entry["package_digest"] = "sha256:" + hashlib.sha256(raw).hexdigest()
        read = Path.read_bytes
        with (
            patch.object(
                Path, "read_bytes", lambda p: raw if p == package else read(p)
            ),
            self.assertRaisesRegex(ValueError, "different requirements-trace revision"),
        ):
            self.direct.compare(self.request)
        self.assertEqual(self.direct.events, [])


if __name__ == "__main__":
    unittest.main()
