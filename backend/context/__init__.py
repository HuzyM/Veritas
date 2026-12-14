"""Bounded inert lexical context; candidates and supplied diagnostics are not proof.

The caller must authorize snapshots before supplying bytes. No filesystem discovery,
AST, imports of input, tool execution, model traffic, or shared cache is used.
"""

from backend.context.index import (
    CoverageRecord,
    Diagnostic,
    Scope,
    SourceFile,
    adapt_coverage,
    adapt_static,
    build_index,
    search,
)
from backend.context.shipping import shipping_context

__all__ = [
    "CoverageRecord",
    "Diagnostic",
    "Scope",
    "SourceFile",
    "adapt_coverage",
    "adapt_static",
    "build_index",
    "search",
    "shipping_context",
]
