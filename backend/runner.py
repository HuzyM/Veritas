"""Execute only the reviewed, pinned shipping demonstration and pytest harness."""

import hashlib
import json
import os
import subprocess
import sys
import sysconfig
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from backend.replay import DIGESTS, ROOT, RULES, classify, load_snapshot

HARNESS_SHA256 = "4168ccd1dfe7246c5d2bb504f808b997ee931c093fe36aeee9bc7d3ba03099a7"
DEPENDENCIES_SHA256 = "c73fc52127dc54c895ef3ea05ae308109839207fafdb8c4c4dd0ed2f65b62e2f"
RUNTIME_DIGESTS = {
    "python.exe": "d87063e5597f257004c731b66c59c56c91038861c6877b1a3dca6b8c4e919125",
    "python313.dll": "69fd86ea29370697c203f7e12830084f920f490766a8e3045af52c036a9ad529",
}
PACKAGES = (
    "_pytest",
    "pytest",
    "coverage",
    "iniconfig",
    "pluggy",
    "packaging",
    "pygments",
    "colorama",
)
RUN_SECONDS = 120
ATTEMPT_SECONDS = 15
RESULT_LIMIT = 64 * 1024
PYTEST_CONFIG = b"[pytest]\n"
EXPECTED_LINES = (1, 2)


class FixtureError(RuntimeError):
    """A safe error suitable for a partial fixture report."""


def checkpoint(cancelled: Callable[[], bool], deadline: float) -> None:
    if cancelled():
        raise FixtureError("fixture cancelled")
    if monotonic() >= deadline:
        raise FixtureError("fixture timeout")


def bounded_read(path: Path, limit: int) -> bytes:
    if path.is_symlink() or path.is_junction() or not path.is_file():
        raise ValueError("Expected regular file")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("File exceeded size limit")
    return data


def reconstruct_dependencies(
    destination: Path, cancelled: Callable[[], bool], deadline: float
) -> None:
    root = Path(sysconfig.get_path("purelib"))
    sources = [root / "py.py"]
    for package in PACKAGES:
        source = root / package
        if source.is_junction() or source.is_symlink() or not source.is_dir():
            raise ValueError("Invalid pinned dependency directory")
        for directory, dirs, files in os.walk(source, followlinks=False):
            checkpoint(cancelled, deadline)
            path = Path(directory)
            dirs[:] = [name for name in dirs if name != "__pycache__"]
            if any(
                (path / name).is_junction() or (path / name).is_symlink()
                for name in dirs
            ):
                raise ValueError("Linked package directory")
            sources.extend(path / name for name in files if name.endswith(".py"))
            if len(sources) > 550:
                raise ValueError("Package file limit exceeded")
    digest = hashlib.sha256()
    total = 0
    for path in sorted(sources):
        checkpoint(cancelled, deadline)
        data = bounded_read(path, 2 * 1024 * 1024)
        total += len(data)
        if total > 8 * 1024 * 1024:
            raise ValueError("Package size limit exceeded")
        relative = path.relative_to(root)
        digest.update(
            relative.as_posix().encode() + b"\0" + hashlib.sha256(data).digest()
        )
        copied = destination / relative
        copied.parent.mkdir(parents=True, exist_ok=True)
        copied.write_bytes(data)
    if digest.hexdigest() != DEPENDENCIES_SHA256:
        raise ValueError("Dependency digest mismatch")


def checked_interpreter() -> Path:
    if sys.platform != "win32":
        raise ValueError("Pinned Windows interpreter unavailable")
    prefix = Path(sys.base_prefix)
    for name, digest in RUNTIME_DIGESTS.items():
        data = bounded_read(prefix / name, 16 * 1024 * 1024)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Interpreter digest mismatch")
    return prefix / "python.exe"


def execute(
    interpreter: Path,
    workspace: Path,
    expected: list[bool] | None,
    cancelled: Callable[[], bool],
    deadline: float,
) -> tuple[list[bool], list[int], int]:
    environment = {key: os.environ[key] for key in ("SystemRoot",) if key in os.environ}
    environment["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    attempt_deadline = min(deadline, monotonic() + ATTEMPT_SECONDS)
    checkpoint(cancelled, attempt_deadline)
    with subprocess.Popen(
        [str(interpreter), "-I", "-S", "-B", str(workspace / "test_fixture.py")],
        cwd=workspace,
        env=environment,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ) as child:
        try:
            while child.poll() is None:
                checkpoint(cancelled, attempt_deadline)
                sleep(0.025)
            checkpoint(cancelled, attempt_deadline)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
        exit_code = child.returncode
    if exit_code not in (0, 1):
        raise FixtureError("fixture execution failed")
    try:
        result = json.loads(bounded_read(workspace / "result.json", RESULT_LIMIT))
        values = result["values"]
        lines = result["executed"]
        if (
            not isinstance(values, list)
            or len(values) != 3
            or any(type(value) is not bool for value in values)
            or not isinstance(lines, list)
            or any(
                type(line) is not int or line not in EXPECTED_LINES for line in lines
            )
            or len(lines) != len(EXPECTED_LINES)
            or len(set(lines)) != len(EXPECTED_LINES)
            or exit_code != int(expected is not None and values != expected)
        ):
            raise ValueError("Unexpected observations")
        return values, sorted(lines), exit_code
    except (
        RecursionError,
        KeyError,
        TypeError,
        ValueError,
        UnicodeDecodeError,
    ) as error:
        raise FixtureError("invalid fixture output") from error


def run(rule: str | None, cancelled: Callable[[], bool]) -> dict[str, object]:
    if rule not in RULES:
        raise ValueError("Unknown demonstration rule")
    oracle = RULES[rule]
    expected = list(oracle) if oracle is not None else None
    inputs = [4999, 5000, 5001]
    base: list[list[bool]] = []
    head: list[list[bool]] = []
    coverage: dict[str, list[list[int]]] = {"base": [], "head": []}
    exit_codes: dict[str, list[int]] = {"base": [], "head": []}
    report: dict[str, object] = {
        "scope": "synthetic shipping fixture only",
        "rule": rule,
        "inputs": inputs,
        "expected": expected,
        "python": sys.version,
        "base_sha256": DIGESTS["base"],
        "head_sha256": DIGESTS["head"],
        "harness_sha256": HARNESS_SHA256,
        "interpreter_sha256": RUNTIME_DIGESTS["python.exe"],
        "inputs_sha256": hashlib.sha256(
            json.dumps(inputs, separators=(",", ":")).encode()
        ).hexdigest(),
        "dependencies_sha256": DEPENDENCIES_SHA256,
        "python_runtime_sha256": RUNTIME_DIGESTS["python313.dll"],
        "image_sha256": None,
        "limitations": [
            "Pinned Windows Python and dependency sources",
            "Local host standard library and operating system",
            "No isolation image",
        ],
        "classification": "inconclusive",
        "base": base,
        "head": head,
        "coverage": coverage,
        "pytest_exit_codes": exit_codes,
    }
    deadline = monotonic() + RUN_SECONDS
    try:
        checkpoint(cancelled, deadline)
        try:
            snapshots = {name: load_snapshot(name) for name in ("base", "head")}
            harness = bounded_read(ROOT / "pytest_harness.py", 4 * 1024).replace(
                b"\r\n", b"\n"
            )
            if hashlib.sha256(harness).hexdigest() != HARNESS_SHA256:
                raise ValueError("Harness digest mismatch")
            interpreter = checked_interpreter()
        except (OSError, ValueError) as error:
            raise FixtureError("fixture trust check failed") from error
        with TemporaryDirectory() as directory:
            root = Path(directory)
            try:
                reconstruct_dependencies(root / "dependencies", cancelled, deadline)
            except (OSError, ValueError) as error:
                raise FixtureError("fixture environment unavailable") from error
            for name, results in (("base", base), ("head", head)):
                for attempt in range(1, 3):
                    checkpoint(cancelled, deadline)
                    workspace = root / f"{name}-{attempt}"
                    workspace.mkdir()
                    (workspace / "snapshot.py").write_bytes(
                        snapshots[name].encode("ascii")
                    )
                    (workspace / "test_fixture.py").write_bytes(harness)
                    (workspace / "inputs.json").write_bytes(
                        json.dumps([inputs, expected]).encode("ascii")
                    )
                    (workspace / "pytest.ini").write_bytes(PYTEST_CONFIG)
                    values, lines, exit_code = execute(
                        interpreter, workspace, expected, cancelled, deadline
                    )
                    results.append(values)
                    coverage[name].append(lines)
                    exit_codes[name].append(exit_code)
        checkpoint(cancelled, deadline)
    except FixtureError as error:
        return {**report, "error": str(error)}
    except OSError:
        return {**report, "error": "fixture execution failed"}
    verdict = classify(base, head, expected)
    if verdict == "inconclusive":
        return {**report, "error": "fixture observations inconclusive"}
    return {
        **report,
        "classification": verdict,
        "violations_cents": [
            cents
            for cents, actual, target in zip(inputs, head[0], expected, strict=True)
            if actual != target
        ]
        if expected is not None
        else None,
    }
