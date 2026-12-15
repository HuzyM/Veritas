import re
import unittest
from pathlib import Path


class WorkflowChecks(unittest.TestCase):
    def setUp(self) -> None:
        workflow = Path(".github/workflows/checks.yml").read_text(encoding="utf-8")
        self.jobs = dict(
            re.findall(r"^  (\w+):\s*\n((?:^ {4,}.*\n)+)", workflow, re.MULTILINE)
        )

    def test_verify_uses_locked_tools_for_quality_checks(self) -> None:
        verify = self.jobs["verify"]
        for command in (
            "uv==0.13.1",
            "uv lock --check",
            "uv sync --frozen",
            "pnpm@11.24.0",
            "pnpm install --frozen-lockfile --ignore-scripts",
            "ruff check backend tests migrations",
            "ruff format --check backend tests migrations",
            "mypy --strict --explicit-package-bases backend tests migrations",
            "python -m backend.checks",
        ):
            with self.subTest(command=command):
                self.assertIn(command, verify)

    def test_database_job_migrates_before_running_store_tests(self) -> None:
        database = self.jobs["database"]
        self.assertIn("image: postgres:17", database)
        migration_offset = database.index("python -m alembic upgrade head")
        self.assertLess(migration_offset, database.index("pytest tests/test_store.py"))
        urls = re.findall(r"VERITAS_(?:DATABASE|TEST)_URL: (.+)", database)
        self.assertEqual(len(urls), 2)
        self.assertEqual(urls[0], urls[1])
        self.assertTrue(urls[0].startswith("postgresql+psycopg://"))

    def test_windows_suite_has_a_database_and_all_test_paths(self) -> None:
        windows = self.jobs["windows"]
        self.assertIn("runs-on: windows-2025", windows)
        self.assertIn("python-version-file: .python-version", windows)
        self.assertIn("VERITAS_TEST_URL:", windows)
        self.assertLess(
            windows.index("python -m alembic upgrade head"),
            windows.index("pytest tests"),
        )

    def test_aggregate_requires_success_of_all_required_jobs(self) -> None:
        aggregate = self.jobs["aggregate"]
        self.assertIn("if: always()", aggregate)
        needs = re.search(r"needs: \[([^\]]+)\]", aggregate)
        self.assertIsNotNone(needs)
        assert needs is not None
        self.assertEqual(set(needs[1].split(", ")), {"verify", "database", "windows"})
        for name in ("verify", "database", "windows"):
            self.assertIn(f'"${{{{ needs.{name}.result }}}}" = success', aggregate)


def test_security_gates() -> None:
    from pathlib import Path

    workflow = Path(".github/workflows/checks.yml").read_text()
    assert "uv audit --locked" in workflow
    assert "python -m backend.secret_check" in workflow


def test_secret_patterns() -> None:
    from backend.secret_check import suspicious

    assert suspicious(b"ghp_" + b"x" * 36)
    assert suspicious(b"-----BEGIN " + b"OPENSSH PRIVATE KEY-----")
    assert not suspicious(b"local credential setup README")


def test_policy_job() -> None:
    workflow = Path(".github/workflows/checks.yml").read_text()
    assert "python -I backend/governance.py event" in workflow
    assert "fetch-depth: 0" in workflow and "actionlint" in workflow
    assert "branches: [main, staging]" in workflow
    assert "edited" in workflow and "cancel-in-progress:" in workflow


def test_base_policy() -> None:
    workflow = Path(".github/workflows/checks.yml").read_text()
    assert 'git show "$BASE_SHA:backend/governance.py"' in workflow
    assert 'python -I "$RUNNER_TEMP/policy.py" event' in workflow


def test_stage_bundle_only_after_checks() -> None:
    workflow = Path(".github/workflows/checks.yml").read_text()
    job = workflow.split("  candidate:\n")[-1]
    assert "needs: aggregate" in job
    assert "github.event_name == 'push'" in job and "refs/heads/staging" in job
    assert "backend.release build" in job and "actions/upload-artifact@" in job
    assert "environment:" not in job and "secrets." not in job


def test_client_gates() -> None:
    from pathlib import Path

    workflow = Path(".github/workflows/checks.yml").read_text()
    for marker in (
        "pnpm audit",
        "pnpm run lint",
        "pnpm run test:web",
        "pnpm run build",
        "backend.demo --browser-test",
    ):
        assert marker in workflow
