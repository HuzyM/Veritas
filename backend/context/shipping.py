"""Fixed public shipping retrieval receipt, separate from execution evidence."""

import hashlib
from dataclasses import asdict

from backend.context.index import (
    CoverageRecord,
    Scope,
    SourceFile,
    adapt_coverage,
    build_index,
    search,
)
from backend.replay import DIGESTS, ROOT, load_snapshot

HARNESS_DIGEST = "4168ccd1dfe7246c5d2bb504f808b997ee931c093fe36aeee9bc7d3ba03099a7"


def shipping_context(
    revision: str, report: dict[str, object] | None = None
) -> dict[str, object]:
    """Return public-only context for base/head; optionally adapt existing coverage.

    No runner is invoked. Report observations are supplied data, not new trusted
    evidence. The 2/2 recall denominator is this public fixture alone.
    """
    if revision not in DIGESTS:
        raise ValueError("Unknown shipping revision")
    scope = Scope("public-demo", "shipping", DIGESTS[revision])
    snapshot = load_snapshot(revision).encode("ascii")
    path = ROOT / "pytest_harness.py"
    if path.is_symlink() or path.is_junction() or not path.is_file():
        raise ValueError("Invalid public harness")
    with path.open("rb") as stream:
        harness = stream.read(4097).replace(b"\r\n", b"\n")
    if len(harness) > 4096 or hashlib.sha256(harness).hexdigest() != HARNESS_DIGEST:
        raise ValueError("Public harness digest mismatch")
    index = build_index(
        scope,
        [
            SourceFile(scope, "shipping.py", snapshot),
            SourceFile(scope, "test_shipping.py", harness),
        ],
    )
    hits = search(index, "free_delivery")
    relevant = {
        ("shipping.py", "free_delivery"),
        ("test_shipping.py", "test_free_delivery"),
    }
    retrieved = len(relevant & {(hit.path, hit.name) for hit in hits})
    coverage_status = "not-run"
    coverage_lines: list[int] = []
    if report is not None:
        coverage_status = "partial"
        coverage = report.get("coverage")
        if report.get(f"{revision}_sha256") == DIGESTS[revision] and isinstance(
            coverage, dict
        ):
            attempts = coverage.get(revision)
            if isinstance(attempts, list) and 0 < len(attempts) <= 2:
                valid = all(
                    isinstance(lines, list)
                    and len(lines) <= 2
                    and all(type(line) is int and line in (1, 2) for line in lines)
                    and len(set(lines)) == len(lines)
                    for lines in attempts
                )
                if valid:
                    coverage_lines = sorted(
                        {line for lines in attempts for line in lines}
                    )
                    adapted = adapt_coverage(
                        index,
                        [CoverageRecord(scope, "shipping.py", tuple(coverage_lines))],
                    )
                    coverage_status = adapted.status
    return {
        "revision": revision,
        "source_sha256": DIGESTS[revision],
        "symbols": [asdict(hit) for hit in hits],
        "recall_at_5": {
            "retrieved": retrieved,
            "relevant": len(relevant),
            "value": retrieved / len(relevant),
        },
        "skipped": [asdict(skip) for skip in index.skipped],
        "partial": index.partial or coverage_status == "partial",
        "static": "not-run",
        "coverage": coverage_status,
        "executed_lines": coverage_lines,
        "limitations": [
            "Lexical candidates, no AST or semantic caller resolution",
            "Public fixture recall only; no private evaluation",
            "Static tool not run; coverage is supplied report data",
            "No execution or behavioral conclusion from context",
        ],
    }
