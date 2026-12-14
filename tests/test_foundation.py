import json
import tomllib
import unittest
from pathlib import Path


class Foundation(unittest.TestCase):
    def test_versions(self) -> None:
        self.assertEqual(Path(".python-version").read_text().strip(), "3.13.3")
        self.assertEqual(Path(".node-version").read_text().strip(), "22.15.0")
        self.assertEqual(
            json.loads(Path("package.json").read_text())["packageManager"],
            "pnpm@11.24.0",
        )
        self.assertEqual(
            tomllib.loads(Path("pyproject.toml").read_text())["project"][
                "requires-python"
            ],
            "==3.13.*",
        )

    def test_ci(self) -> None:
        workflow = Path(".github/workflows/checks.yml").read_text()
        for marker in [
            "workflow_call:",
            "pull_request:",
            "contents: read",
            "python -m backend.checks",
            "pg_isready",
        ]:
            self.assertIn(marker, workflow)
        self.assertNotIn("pull_request_target", workflow)
