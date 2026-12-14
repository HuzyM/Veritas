import unittest
from unittest.mock import patch

from backend import checks


class QualityGate(unittest.TestCase):
    def test_stale_build_blocks(self) -> None:
        with self.assertRaisesRegex(ValueError, "workspace"):
            checks.check_workspace(b"stale")

    def test_incomplete_replay_blocks(self) -> None:
        with (
            patch(
                "backend.checks.replay", return_value={"classification": "inconclusive"}
            ),
            self.assertRaisesRegex(ValueError, "R7-v1"),
        ):
            checks.check_replay()
