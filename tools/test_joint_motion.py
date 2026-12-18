"""Project-local coverage tests for the actual held-input rotor calculation."""

import json
import os
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

import joint_motion as joint
from noema import api, compiler, components, coverage
from noema.ledger import Ledger
from noema.model import ContractError, digest

LIBRARY = Path(os.environ.get("NOEMA_COMPONENT_LIBRARY", joint.ROOT))


def mechanics_python():
    root = os.environ.get("NOEMA_RUNTIME")
    return Path(root) / "env/mechanics/bin/python" if root else Path(sys.executable)


class DefinitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.project = Path(cls.temp.name)
        cls.transition, cls.propagator, cls.implementation, cls.delivery = (
            joint.prepare(cls.project, LIBRARY, mechanics_python())
        )
        cls.members = [cls.transition, cls.propagator]
        cls.libraries = [cls.project / "library", LIBRARY]

    def test_only_local_members_are_registered_and_public_transition_is_pinned(self):
        local = components.discover([self.project / "library"])["items"]
        self.assertEqual({row["id"] for row in local}, {joint.PROPAGATOR, joint.JOINT})
        public = components.discover([LIBRARY], limit=100)["items"]
        self.assertFalse(
            {joint.PROPAGATOR, joint.JOINT}.intersection(row["id"] for row in public)
        )
        program = compiler.compile_component(self.implementation, self.libraries)
        prepared = compiler.coverage_for(program, self.implementation)
        self.assertEqual(
            [row["revision"] for row in prepared],
            [item.revision for item in self.members],
        )
        self.assertEqual(
            [row["responsibilities"][0]["original_step"] for row in prepared],
            ["invariant", "sequence-check"],
        )
        self.assertEqual(
            prepared[0]["outputs"]["report"], prepared[1]["inputs"]["report"]
        )
        self.assertEqual(
            self.implementation.assets["transition.py"],
            self.transition.assets["resources/transition.py"],
        )
        self.assertEqual(
            self.implementation.assets["propagate.py"],
            self.propagator.assets["propagate.py"],
        )
        self.assertEqual(set(self.implementation.outputs), {"trajectory"})

    def test_omission_substitution_and_rewiring_are_rejected_before_execution(self):
        for change in (
            "revision",
            "column-check",
            "sequence-check",
            "identity",
            "binding",
            "member-claim",
            "units",
        ):
            with self.subTest(change=change):
                definition = deepcopy(self.implementation.definition)
                rows = definition["coverage"]
                if change == "revision":
                    rows[0]["revision"] = "sha256:" + "0" * 64
                elif change in {"column-check", "sequence-check"}:
                    rows[int(change == "sequence-check")]["checks"] = ["whole-check"]
                elif change == "identity":
                    definition["process"][1]["driver"]["parameters"]["scope"] = "wrong"
                elif change == "binding":
                    definition["process"][2]["inputs"]["report"] = {
                        "step": "joint",
                        "pointer": "/trajectory",
                    }
                elif change == "member-claim":
                    definition["claims"][0]["arguments"]["result"] = {
                        "step": "joint",
                        "pointer": "/report",
                    }
                else:
                    definition["process"][0]["outputs"]["report"]["semantics"] = {
                        "unitCode": "deg"
                    }
                with self.assertRaises(ContractError):
                    compiler.compile_component(
                        definition,
                        self.libraries,
                        directory=self.implementation.directory,
                    )


@unittest.skipUnless(
    os.environ.get("NOEMA_RUNTIME"), "Set NOEMA_RUNTIME to the mechanics runtime root"
)
class ExecutionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.project = Path(cls.temp.name)
        cls.record = joint.accept(cls.project, LIBRARY, mechanics_python())

    def test_joint_calculation_is_one_action_with_three_original_observations(self):
        normal = self.record["joint"]
        self.assertEqual(
            normal["checks"],
            {"column-check": True, "sequence-check": True, "whole-check": True},
        )
        self.assertEqual(normal["recheck"]["verified_steps"], 4)
        self.assertEqual(len(normal["trajectory"]["states"]), 7)
        self.assertEqual(len(normal["coverage"]), 2)
        self.assertEqual(len(normal["check_events"]), 3)
        self.assertEqual(
            self.record["library"]["digest"],
            digest((LIBRARY / "library.json").read_bytes()),
        )
        self.assertEqual(
            len([e for e in normal["events"] if e["kind"] == "invocation_started"]), 1
        )
        self.assertEqual(
            len([e for e in normal["events"] if e["kind"] == "action_started"]), 4
        )
        self.assertEqual(
            json.loads((self.project / "acceptance.json").read_bytes()), self.record
        )

    def test_swapped_columns_reject_the_same_zero_input_trajectory(self):
        original = self.record["zero"]
        fault = self.record["swapped"]
        self.assertEqual(original["trajectory_digest"], fault["trajectory_digest"])
        self.assertEqual(
            fault["checks"],
            {"column-check": False, "sequence-check": True, "whole-check": True},
        )
        self.assertEqual(fault["status"], "failed")
        self.assertEqual(
            {issue["check"] for issue in fault["issues"]}, {"column-check"}
        )
        self.assertNotEqual(original["implementation"], fault["implementation"])
        self.assertNotEqual(original["calculation"], fault["calculation"])

    def test_equal_bytes_from_another_event_cannot_discharge_a_member(self):
        normal = self.record["joint"]
        frame = Ledger(self.project, self.project).frames(normal["run"])["root/trial"]
        observations = deepcopy(frame["observations"])
        selected = next(
            item for item in observations if item["step"] == "sequence-check"
        )
        selected["bindings"]["report"]["event"] = self.record["zero"]["calculation"]
        namespace = {
            "inputs": frame["inputs"],
            "steps": frame["steps"],
            "sources": frame["sources"],
            "invocation": frame["owner_path"],
            "environments": frame["environments"],
        }
        issues = coverage.runtime(normal["coverage"], namespace, observations)
        self.assertEqual({issue["field"] for issue in issues}, {"bindings"})
        self.assertEqual({issue["check"] for issue in issues}, {"sequence-check"})

    def test_screen_uses_the_delivered_transition_and_rejects_the_longest_period(self):
        screen = self.record["selected"]
        self.assertEqual(
            [row["model"]["dt_s"] for row in screen["trials"]], [0.05, 0.1, 0.2, 0.4]
        )
        self.assertEqual(
            [row["passed"] for row in screen["trials"]], [True, True, True, False]
        )
        self.assertEqual(screen["selected"], 0.2)
        self.assertEqual(
            screen["source"],
            digest((self.project / "declarations/joint/transition.py").read_bytes()),
        )

    def test_repeating_the_original_request_does_not_start_another_action(self):
        normal = self.record["joint"]
        implementation = components.resolve(
            normal["implementation"], [self.project / "library"]
        )
        supplied = normal["observations"][0]["values"]
        before = api.inspect(str(self.project), run=normal["run"])["events"]
        result, _, after = joint.execute(
            self.project, implementation, supplied, "joint"
        )
        self.assertEqual(result["run"], normal["run"])
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
