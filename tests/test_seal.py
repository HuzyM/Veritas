"""All cases are synthetic placeholders. No pilot data is used here."""

import json
import unittest
from io import BytesIO, StringIO
from typing import TypedDict

from backend.seal import main, seal


class Manifest(TypedDict):
    version: int
    key: str
    cases: list[dict[str, str]]


class SealTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest: Manifest = {
            "version": 1,
            "key": "ab" * 32,
            "cases": [
                {
                    "split": ("development", "validation")[i] if i < 2 else "holdout",
                    "family": f"private-{i}",
                    "change_sha256": f"{i:064x}",
                    "oracle_sha256": f"{i + 100:064x}",
                    "label": "clean" if i % 2 else "defective",
                }
                for i in range(42)
            ],
        }

    def test_order_independent_and_private(self) -> None:
        result = seal(self.manifest)
        self.assertEqual(set(result), {"development", "validation", "holdout"})
        for digest in result.values():
            self.assertRegex(digest, r"^[0-9a-f]{64}$")
        self.manifest["cases"].reverse()
        self.assertEqual(result, seal(self.manifest))
        output = StringIO()
        self.assertEqual(main(BytesIO(json.dumps(self.manifest).encode()), output), 0)
        self.assertEqual(json.loads(output.getvalue()), result)

    def test_commits_to_oracle_labels_and_secret(self) -> None:
        before = seal(self.manifest)
        a, b = self.manifest["cases"][2:4]
        a["label"], b["label"] = b["label"], a["label"]
        after = seal(self.manifest)
        self.assertNotEqual(before["holdout"], after["holdout"])
        self.assertEqual(before["validation"], after["validation"])
        a["oracle_sha256"] = "f" * 64
        updated = seal(self.manifest)
        self.assertNotEqual(updated["holdout"], after["holdout"])
        self.manifest["key"] = "cd" * 32
        self.assertNotEqual(updated["holdout"], seal(self.manifest)["holdout"])

    def test_invalid_or_overlapping_cases(self) -> None:
        cases = self.manifest["cases"]
        for patch in (
            {"family": cases[0]["family"]},
            {"change_sha256": cases[1]["change_sha256"]},
            {"change_sha256": cases[3]["change_sha256"]},
            {"oracle_sha256": "invalid"},
            {"label": "clean"},
            {"label": "unknown"},
            {"split": "other"},
            {"extra": "private"},
        ):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                seal(
                    {
                        **self.manifest,
                        "cases": [*cases[:2], cases[2] | patch, *cases[3:]],
                    }
                )
        for subset in (cases[1:], cases[:-1]):
            with self.assertRaises(ValueError):
                seal({**self.manifest, "cases": subset})

    def test_invalid_input_does_not_disclose_private_data(self) -> None:
        for data in (
            b'{"private":',
            b"[" * 5000,
            b" " * 1_000_000,
            json.dumps(self.manifest | {"key": "private"}).encode(),
            b'{"key":"private",' + json.dumps(self.manifest).encode()[1:],
        ):
            out = StringIO()
            self.assertEqual(main(BytesIO(data), out), 1)
            self.assertEqual(out.getvalue(), "Invalid manifest\n")
