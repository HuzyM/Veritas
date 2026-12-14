"""Reviewer-only offline commitment. Run python -m backend.seal with private JSON
on stdin outside the development workspace. Retain the original input privately.
Use a fresh random 32-byte hex key per freeze. Publish only the three output tags.
Re-run with the same input to compare. This never authorizes fixture execution.

Version 1 input contains version, key and cases. Each change_sha256 binds the
paired snapshots, oracle_sha256 binds the approved rule, provenance and vectors.
The reviewer computes these digests independently and assigns family names.
"""

import hmac
import json
import re
import sys
from typing import BinaryIO, TextIO

SPLITS = ("development", "validation", "holdout")
FIELDS = {"split", "family", "change_sha256", "oracle_sha256", "label"}
HEX = re.compile("[a-f0-9]{64}")


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate field")
    return result


def seal(manifest: object) -> dict[str, str]:
    if not isinstance(manifest, dict) or manifest.keys() != {"key", "version", "cases"}:
        raise ValueError("Invalid manifest")
    version, key, cases = manifest["version"], manifest["key"], manifest["cases"]
    if type(version) is not int or version != 1 or not isinstance(cases, list):
        raise ValueError("Invalid schema")
    if not isinstance(key, str) or not HEX.fullmatch(key):
        raise ValueError("Invalid key")

    groups: dict[str, list[str]] = {split: [] for split in SPLITS}
    families: dict[str, str] = {}
    changes: set[str] = set()
    clean = 0
    for case in cases:
        if (
            not isinstance(case, dict)
            or case.keys() != FIELDS
            or not all(isinstance(value, str) for value in case.values())
        ):
            raise ValueError("Invalid case")
        split, family, change = case["split"], case["family"], case["change_sha256"]
        if (
            split not in groups
            or not re.fullmatch("[a-z0-9_-]{1,64}", family)
            or not HEX.fullmatch(change)
            or not HEX.fullmatch(case["oracle_sha256"])
            or case["label"] not in ("clean", "defective")
        ):
            raise ValueError("Invalid case fields")
        if families.setdefault(family, split) != split or change in changes:
            raise ValueError("Overlapping cases")
        changes.add(change)
        groups[split].append(json.dumps(case, sort_keys=True, separators=(",", ":")))
        if split == "holdout" and case["label"] == "clean":
            clean += 1
    if not all(groups.values()) or len(groups["holdout"]) != 40 or clean != 20:
        raise ValueError("Missing split or unbalanced holdout")

    return {
        split: hmac.new(
            bytes.fromhex(key),
            ("veritas-seal-v1\n" + "\n".join(sorted(rows))).encode("ascii"),
            "sha256",
        ).hexdigest()
        for split, rows in groups.items()
    }


def main(source: BinaryIO, output: TextIO) -> int:
    limit = 256 * 1024
    try:
        raw = source.read(limit + 1)
        if len(raw) > limit:
            raise ValueError("Oversized input")
        tags = seal(json.loads(raw.decode("utf-8"), object_pairs_hook=_unique))
    except (ValueError, RecursionError, OSError):
        print("Invalid manifest", file=output)
        return 1
    print(json.dumps(tags, sort_keys=True), file=output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.stdin.buffer, sys.stdout))
