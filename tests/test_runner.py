import sys
import unittest
from itertools import chain, repeat
from pathlib import Path
from unittest.mock import patch

from backend import runner


class RunnerTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "Pinned local Windows runtime")
    def test_real_pytest_coverage_and_rule_changes(self) -> None:
        for rule, verdict in [
            ("R7-v1", "verified defect"),
            ("R7-v2", "refuted"),
            (None, "potential defect"),
        ]:
            with self.subTest(rule=rule):
                result = runner.run(rule, lambda: False)
                self.assertEqual(result["classification"], verdict, result)
                self.assertEqual(result["base"], [[False, True, True]] * 2)
                self.assertEqual(result["head"], [[False, False, True]] * 2)
                self.assertEqual(
                    result["pytest_exit_codes"],
                    {
                        "base": [int(rule == "R7-v2")] * 2,
                        "head": [int(rule == "R7-v1")] * 2,
                    },
                )
                self.assertEqual(
                    result["violations_cents"],
                    [5000] if rule == "R7-v1" else [] if rule else None,
                )
                self.assertEqual(
                    result["coverage"], {"base": [[1, 2]] * 2, "head": [[1, 2]] * 2}
                )

    def test_cancelled_before_launch(self) -> None:
        with patch("backend.runner.subprocess.Popen") as launch:
            report = runner.run("R7-v1", lambda: True)
        launch.assert_not_called()
        self.assertEqual(report["classification"], "inconclusive")
        self.assertEqual(report["error"], "fixture cancelled")

    def test_rejects_changed_snapshot_before_launch(self) -> None:
        with (
            patch("backend.runner.load_snapshot", side_effect=ValueError("digest")),
            patch("backend.runner.subprocess.Popen") as launch,
        ):
            report = runner.run("R7-v1", lambda: False)
        launch.assert_not_called()
        self.assertEqual(report["error"], "fixture trust check failed")

    def test_cancel_terminates_and_reaps_active_process(self) -> None:
        calls = iter([False, True])
        with patch("backend.runner.subprocess.Popen") as launch:
            child = launch.return_value.__enter__.return_value
            child.poll.return_value = None
            with self.assertRaisesRegex(runner.FixtureError, "fixture cancelled"):
                runner.execute(
                    Path("python"),
                    Path("fixture"),
                    None,
                    lambda: next(calls),
                    float("inf"),
                )
            child.kill.assert_called_once_with()
            child.wait.assert_called_once_with()

    def test_timeout_terminates_and_reaps_active_process(self) -> None:
        with (
            patch("backend.runner.subprocess.Popen") as launch,
            patch("backend.runner.monotonic", side_effect=chain([1, 1], repeat(16))),
        ):
            child = launch.return_value.__enter__.return_value
            child.poll.return_value = None
            with self.assertRaisesRegex(runner.FixtureError, "fixture timeout"):
                runner.execute(Path("python"), Path("fixture"), None, lambda: False, 99)
            child.kill.assert_called_once_with()
            child.wait.assert_called_once_with()

    def test_partial_retains_prior_successful_attempt(self) -> None:
        with (
            patch("backend.runner.checked_interpreter", return_value=Path("python")),
            patch("backend.runner.reconstruct_dependencies"),
            patch(
                "backend.runner.execute",
                side_effect=[
                    ([False, True, True], [1, 2], 0),
                    runner.FixtureError("fixture timeout"),
                ],
            ) as execute,
        ):
            report = runner.run("R7-v1", lambda: False)
        self.assertEqual(execute.call_count, 2)
        self.assertEqual(report["base"], [[False, True, True]])
        self.assertEqual(report["head"], [])
        self.assertEqual(report["classification"], "inconclusive")
        self.assertEqual(report["error"], "fixture timeout")


if __name__ == "__main__":
    unittest.main()


def test_invalid_guest_results() -> None:
    import pytest

    with patch("backend.runner.subprocess.Popen") as launch:
        child = launch.return_value.__enter__.return_value
        child.poll.return_value = child.returncode = 0
        for data in (
            b'{"values":[true,true,true],"executed":[1,2,2]}',
            b"[" * 1500 + b"]" * 1500,
        ):
            with (
                patch("backend.runner.bounded_read", return_value=data),
                pytest.raises(runner.FixtureError),
            ):
                runner.execute(
                    Path("python"), Path("fixture"), None, lambda: False, float("inf")
                )
