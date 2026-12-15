"""Smoke tests for the AI Documentary Studio pipeline (stdlib only).

Runs the repo's helper scripts and CLI entry points using ``sys.executable`` so
the tests behave identically on Windows (``py``) and Linux CI (``python``).
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".claude" / "skills" / "ai-documentary-studio"
SCRIPTS = SKILL / "scripts"


def _run(args, **kwargs):
    """Run a Python script via sys.executable, capturing text output."""
    return subprocess.run(
        [sys.executable, *args],
        capture_output=True,
        text=True,
        errors="replace",
        **kwargs,
    )


class TestSmoke(unittest.TestCase):
    def test_validate_library(self):
        result = _run([str(ROOT / "scripts" / "validate_library.py")])
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertIn("Library structure validation passed", result.stdout)

    def test_new_and_validate_project(self):
        with tempfile.TemporaryDirectory() as td:
            target = Path(td)
            scaffold = _run(
                [
                    str(SCRIPTS / "new_project.py"),
                    "--title",
                    "Smoke Test Project",
                    "--slug",
                    "smoke-test",
                    "--root",
                    str(target),
                ]
            )
            self.assertEqual(scaffold.returncode, 0, msg=scaffold.stderr)
            project = target / "smoke-test"
            validate = _run([str(SCRIPTS / "validate_project.py"), str(project)])
            self.assertEqual(validate.returncode, 0, msg=validate.stderr)

    def test_check_env_json(self):
        result = _run([str(SCRIPTS / "check_env.py"), "--json"])
        data = json.loads(result.stdout)
        required_keys = {"ok", "python", "binaries", "providers", "warnings", "errors"}
        self.assertTrue(required_keys.issubset(data.keys()), msg=result.stdout)
        self.assertIsInstance(data["ok"], bool)
        self.assertEqual(result.returncode, 0 if data["ok"] else 1, msg=result.stderr)

    def test_assemble_video_cli(self):
        help_result = _run([str(SCRIPTS / "assemble_video.py"), "--help"])
        self.assertEqual(help_result.returncode, 0, msg=help_result.stderr)

        with tempfile.TemporaryDirectory() as td:
            target = Path(td)
            scaffold = _run(
                [
                    str(SCRIPTS / "new_project.py"),
                    "--title",
                    "Assemble Smoke",
                    "--slug",
                    "assemble-smoke",
                    "--root",
                    str(target),
                ]
            )
            self.assertEqual(scaffold.returncode, 0, msg=scaffold.stderr)
            project = target / "assemble-smoke"
            dry = _run(
                [
                    str(SCRIPTS / "assemble_video.py"),
                    "--project-dir",
                    str(project),
                    "--dry-run",
                ]
            )
            self.assertNotEqual(dry.returncode, 0, msg="empty scaffold should fail dry-run")
            self.assertIn("ERROR", dry.stderr)


if __name__ == "__main__":
    unittest.main()
