import unittest
from subprocess import TimeoutExpired
from typing import cast
from unittest.mock import patch

from backend.replay import classify, execute, load_snapshot, replay


class ShippingTests(unittest.TestCase):
    # Casts pass intentionally invalid inputs unchanged to exercise runtime checks.
    def test_boundary(self) -> None:
        report = replay()
        self.assertEqual(report["classification"], "verified defect")
        self.assertEqual(report["rule"], "R7-v1")
        self.assertEqual(report["inputs"], [4999, 5000, 5001])
        self.assertEqual(report["base"], [[False, True, True]] * 2)
        self.assertEqual(report["head"], [[False, False, True]] * 2)
        self.assertEqual(report["violations_cents"], [5000])
        self.assertNotEqual(report["base_sha256"], report["head_sha256"])

    def test_changed_rule(self) -> None:
        self.assertEqual(replay("R7-v2")["classification"], "refuted")

    def test_missing_oracle(self) -> None:
        self.assertEqual(replay(None)["classification"], "potential defect")

    def test_reject_unknown_rule(self) -> None:
        with self.assertRaises(ValueError):
            replay("invented")

    def test_flaky_and_existing_failure(self) -> None:
        for base, head in [
            ([[True], [True]], [[True], [False]]),
            ([[False], [False]], [[False], [False]]),
            ([[True]], [[False]]),
            ([[True], [True]], cast(list[list[bool]], [[0], [0]])),
        ]:
            self.assertEqual(classify(base, head, [True]), "inconclusive")

    def test_timeout(self) -> None:
        with patch(
            "backend.replay.subprocess.run", side_effect=TimeoutExpired("fixture", 15)
        ):
            report = replay()
        self.assertEqual(report["classification"], "inconclusive")
        self.assertEqual(report["error"], "fixture timeout")

    def test_tamper_before_execution(self) -> None:
        with (
            patch("backend.replay.Path.read_bytes", return_value=b"unexpected"),
            patch("backend.replay.subprocess.run") as run,
        ):
            with self.assertRaises(ValueError):
                replay()
            run.assert_not_called()

    def test_closed_inputs(self) -> None:
        with self.assertRaises(ValueError):
            load_snapshot("../unknown")
        for value in [True, -1, 10**10, "5000", None]:
            with self.assertRaises(ValueError):
                execute("base", [cast(int, value)])

    def test_reports_cannot_change_future_expectations(self) -> None:
        first = replay()
        self.assertIsNot(first["expected"], replay()["expected"])

    def test_bad_observation(self) -> None:
        with patch("backend.replay.subprocess.run") as run:
            for output in [b"invalid", b"[0,1,1]"]:
                run.return_value.stdout = output
                self.assertEqual(replay()["classification"], "inconclusive")

    def test_fresh_workspaces(self) -> None:
        with patch("backend.replay.subprocess.run") as run:
            run.return_value.stdout = b"[true]"
            execute("base", [5000])
            execute("base", [5000])
            paths = [call.kwargs["cwd"] for call in run.call_args_list]
            self.assertNotEqual(paths[0], paths[1])

    def test_harness_drift_blocks_before_launch(self) -> None:
        with (
            patch("backend.replay.HARNESS", "changed"),
            patch("backend.replay.subprocess.run") as run,
        ):
            with self.assertRaisesRegex(ValueError, "Harness"):
                replay()
            run.assert_not_called()

    def test_provenance(self) -> None:
        import hashlib
        import sys
        from pathlib import Path

        report = replay()
        self.assertEqual(
            report["interpreter_sha256"],
            hashlib.sha256(Path(sys.executable).read_bytes()).hexdigest(),
        )
        self.assertEqual(
            report["inputs_sha256"], hashlib.sha256(b"[4999,5000,5001]").hexdigest()
        )
        self.assertIsNone(report["image_sha256"])
