"""Permission-filtered bounded Python lexical candidates and observation adapters."""

import hashlib
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import PurePosixPath

FILE_LIMIT = 50
BYTE_LIMIT = 256 * 1024
TOTAL_LIMIT = 2 * 1024 * 1024
LINE_LIMIT = 1024
SYMBOL_LIMIT = 500
SYMBOL_BYTES = 4096
DECLARATION = re.compile(
    r"^([ \t]*)(?:async[ \t]+)?(?:def|class)[ \t]+([A-Za-z_][A-Za-z_0-9]*)\b"
)
WORDS = re.compile(r"[A-Za-z_][A-Za-z_0-9]*")


@dataclass(frozen=True)
class Scope:
    principal: str
    repository: str
    revision: str


@dataclass(frozen=True)
class SourceFile:
    scope: Scope
    path: str
    data: bytes
    kind: str = "file"


@dataclass(frozen=True)
class Skip:
    path: str | None
    reason: str


@dataclass(frozen=True)
class Symbol:
    path: str
    name: str
    signature: str
    start_line: int
    end_line: int
    parent: str | None
    text: str
    digest: str


@dataclass(frozen=True)
class Index:
    scope: Scope
    symbols: tuple[Symbol, ...]
    files: tuple[tuple[str, int], ...]
    skipped: tuple[Skip, ...]
    denied: int

    @property
    def partial(self) -> bool:
        return bool(self.skipped or self.denied)


def _fits(value: str, limit: int) -> bool:
    if len(value) > limit:
        return False
    try:
        return len(value.encode()) <= limit
    except UnicodeEncodeError:
        return False


def valid_path(path: str) -> bool:
    return (
        bool(path)
        and _fits(path, 256)
        and not path.startswith("/")
        and not any(c in path for c in "\\:\0\r\n")
        and all(part not in ("", ".", "..") for part in path.split("/"))
        and PurePosixPath(path).as_posix() == path
    )


def _indent(line: str) -> int:
    prefix = line[: len(line) - len(line.lstrip(" \t"))]
    return len(prefix.expandtabs(8))


def build_index(scope: Scope, sources: Sequence[SourceFile]) -> Index:
    """Accept already materialized blobs only; denied paths never enter the result.

    Lexical candidates are deliberately not AST symbols. Multiline signatures,
    comments, string literals, dynamic calls and indirect references are not
    semantically resolved. Source bytes remain inert, including instructions.
    """
    skipped: list[Skip] = []
    symbols: list[Symbol] = []
    files: list[tuple[str, int]] = []
    denied = 0
    total = 0
    seen: set[str] = set()
    for offset, source in enumerate(sources):
        if offset >= FILE_LIMIT:
            skipped.append(Skip(None, "file-count limit"))
            break
        if source.scope != scope:
            denied += 1
            continue
        path = source.path
        reason = None
        if not valid_path(path):
            reason = "invalid path"
        elif source.kind != "file":
            reason = "unsupported file kind"
        elif not path.endswith(".py"):
            reason = "unsupported extension"
        elif path in seen:
            reason = "duplicate path"
        elif len(source.data) > BYTE_LIMIT:
            reason = "file-byte limit"
        elif total + len(source.data) > TOTAL_LIMIT:
            skipped.append(Skip(None, "total-byte limit"))
            break
        if reason:
            skipped.append(Skip(path if valid_path(path) else None, reason))
            continue
        total += len(source.data)
        seen.add(path)
        try:
            text = source.data.decode("utf-8")
        except UnicodeDecodeError:
            skipped.append(Skip(path, "non-UTF8 input"))
            continue
        lines = [m[0] for m in re.finditer(r"[^\r\n]*(?:\r\n?|\n|\Z)", text) if m[0]]
        if "\0" in text or any(len(line.encode()) > LINE_LIMIT for line in lines):
            skipped.append(Skip(path, "binary or line-length limit"))
            continue
        files.append((path, len(lines)))
        parents: list[tuple[int, str]] = []
        for i, statement in enumerate(lines):
            content = statement.lstrip(" \t")
            if not content.strip() or content.startswith("#"):
                continue
            indent = _indent(statement)
            while parents and parents[-1][0] >= indent:
                parents.pop()
            match = DECLARATION.match(statement)
            if not match:
                continue
            if len(symbols) >= SYMBOL_LIMIT:
                skipped.append(Skip(path, "symbol-count limit"))
                break
            parent = parents[-1][1] if parents else None
            name = f"{parent}.{match[2]}" if parent else match[2]
            if len(parents) >= 64 or len(name) > 512:
                skipped.append(Skip(path, "lexical nesting or name limit"))
                break
            end = i + 1
            size = len(statement.encode())
            while end < len(lines):
                line = lines[end]
                if line.strip() and _indent(line) <= indent:
                    break
                if end - i >= 80 or size + len(line.encode()) > SYMBOL_BYTES:
                    skipped.append(Skip(path, "symbol excerpt truncated"))
                    break
                size += len(line.encode())
                end += 1
            excerpt = "".join(lines[i:end])
            symbols.append(
                Symbol(
                    path,
                    name,
                    statement.strip(),
                    i + 1,
                    end,
                    parent,
                    excerpt,
                    hashlib.sha256(excerpt.encode()).hexdigest(),
                )
            )
            parents.append((indent, name))
    return Index(
        scope,
        tuple(sorted(symbols, key=lambda s: (s.path, s.start_line))),
        tuple(files),
        tuple(skipped),
        denied,
    )


def search(index: Index, query: str, *, max_bytes: int = 6000) -> tuple[Symbol, ...]:
    """Exact identifiers precede lexical overlap, then stable path/line ties.

    A conservative 6,000-byte pack stays below 6,000 byte-level tokens. At most
    five candidates; lexical retrieval does not infer callers or relevance.
    """
    if not _fits(query, 512) or not 0 <= max_bytes <= 6000:
        raise ValueError("context query or pack limit")
    terms = set(WORDS.findall(query.lower()))
    if not terms:
        return ()
    ranked: list[tuple[int, int, str, int, Symbol]] = []
    for symbol in index.symbols:
        identifiers = set(symbol.name.lower().split("."))
        overlap = len(
            terms & set(WORDS.findall((symbol.path + " " + symbol.text).lower()))
        )
        exact = len(terms & identifiers)
        if overlap or exact:
            ranked.append((-exact, -overlap, symbol.path, symbol.start_line, symbol))
    result: list[Symbol] = []
    size = 0
    for _, _, _, _, symbol in sorted(ranked, key=lambda row: row[:4]):
        cost = (
            len(symbol.text.encode())
            + len(symbol.path.encode())
            + len(symbol.name.encode())
        )
        if size + cost <= max_bytes:
            result.append(symbol)
            size += cost
        if len(result) == 5:
            break
    return tuple(result)


@dataclass(frozen=True)
class Diagnostic:
    scope: Scope
    path: str
    line: int
    code: str
    message: str


@dataclass(frozen=True)
class CoverageRecord:
    scope: Scope
    path: str
    executed: tuple[int, ...]


@dataclass(frozen=True)
class Adapted[T]:
    status: str
    records: tuple[T, ...]
    skipped: int


def adapt_static(
    index: Index, records: Sequence[Diagnostic] | None
) -> Adapted[Diagnostic]:
    """Validate supplied observations only; never run Ruff or import input."""
    if records is None:
        return Adapted("not-run", (), 0)
    files = dict(index.files)
    accepted: list[Diagnostic] = []
    skipped = max(0, len(records) - 100)
    for record in records[:100]:
        if (
            record.scope != index.scope
            or len(record.path) > 256
            or record.path not in files
            or type(record.line) is not int
            or not 1 <= record.line <= files[record.path]
            or not record.code
            or not _fits(record.code, 32)
            or not record.message
            or not _fits(record.message, 512)
        ):
            skipped += 1
        else:
            accepted.append(record)
    return Adapted("partial" if skipped else "supplied", tuple(accepted), skipped)


def adapt_coverage(
    index: Index, records: Sequence[CoverageRecord] | None
) -> Adapted[CoverageRecord]:
    """Coverage observations never establish behavior or successful execution."""
    if records is None:
        return Adapted("not-run", (), 0)
    files = dict(index.files)
    accepted: list[CoverageRecord] = []
    skipped = max(0, len(records) - FILE_LIMIT)
    for record in records[:FILE_LIMIT]:
        if (
            record.scope != index.scope
            or len(record.path) > 256
            or record.path not in files
            or len(record.executed) > 10000
            or any(
                type(line) is not int or not 1 <= line <= files[record.path]
                for line in record.executed
            )
            or len(set(record.executed)) != len(record.executed)
        ):
            skipped += 1
        else:
            accepted.append(record)
    return Adapted("partial" if skipped else "supplied", tuple(accepted), skipped)
