"""Tests for the scientific-source regression runner."""

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from regressions import regressions


class RegressionRunnerTests(unittest.TestCase):
    def test_cross_component_suite_uses_the_selected_interpreter_path(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            python = root / "python"
            python.symlink_to(sys.executable)
            folder = root / "authoring" / "reference"
            folder.mkdir(parents=True)
            (folder / "test_reference.py").write_text(
                "import sys, unittest\n"
                "class ReferenceTests(unittest.TestCase):\n"
                "    def test_interpreter(self):\n"
                f"        self.assertEqual(sys.executable, {str(python)!r})\n"
            )
            result = regressions(root, root / "out", root / "authoring", core_python=python)
            self.assertTrue(result["passed"], result)
            self.assertEqual(result["tests"], 1)

    def test_current_core_source_precedes_installed_code_and_keeps_declared_path(self):
        with TemporaryDirectory(prefix="noema-regression-runner-") as temporary:
            root = Path(temporary)
            authoring = root / "authoring"
            component = authoring / "example" / "component"
            component.mkdir(parents=True)
            core_source = root / "core-source"
            package = core_source / "noema"
            package.mkdir(parents=True)
            (package / "__init__.py").write_text("ORIGIN = 'current-source'\n")
            extra = root / "declared-path"
            extra.mkdir()
            (extra / "regression_helper.py").write_text("VALUE = 'declared-path'\n")
            (component / "component.json").write_text(
                json.dumps(
                    {
                        "format": "noema.component/1",
                        "id": "urn:test:regression-runner",
                        "metadata": {
                            "regression": {"profile": "core", "env": {"PYTHONPATH": str(extra)}}
                        },
                    }
                )
            )
            (component / "test_imports.py").write_text(
                "import noema\n"
                "import regression_helper\n"
                "import unittest\n"
                "class ImportTests(unittest.TestCase):\n"
                "    def test_selected_sources(self):\n"
                "        self.assertEqual(noema.ORIGIN, 'current-source')\n"
                "        self.assertEqual(regression_helper.VALUE, 'declared-path')\n"
            )

            report = regressions(
                root / "runtime",
                root / "results",
                authoring=authoring,
                core_python=Path(sys.executable),
                noema_source=core_source,
            )

            self.assertTrue(report["passed"], report)
            self.assertEqual(report["tests"], 1)


if __name__ == "__main__":
    unittest.main()
