"""Offline evidence demonstration. No repository or generated code inputs."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1] / "fixtures" / "demo"
DIGESTS = {
    "base": "f6599f2cc77c7def2601e40637a2098ffca188b9cb9bacbce97de0f2c88961d5",
    "head": "13ed102e2c427009aca1c01d77cbbdbf8cd9c4a154dfb22cb26f45aabe6224a4",
}
RULES = {"R7-v1": (False, True, True), "R7-v2": (False, False, True), None: None}
HARNESS = """
import json, sys
print(json.dumps([free_delivery(n) for n in json.loads(sys.argv[1])]))
"""


HARNESS_SHA256 = "d489a80a738fc3fb89bcfad68a6a4e941010ec13f65a739af46ddd3f8b3e91e2"


def load_snapshot(name: str) -> str:
    if name not in DIGESTS:
        raise ValueError("Unknown snapshot")
    file = ROOT / (name + ".py")
    if file.is_symlink() or not file.is_file() or file.stat().st_size > 1024:
        raise ValueError("Invalid fixture")
    data = file.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != DIGESTS[name]:
        raise ValueError("Fixture digest mismatch")
    return data.decode("ascii")


def execute(name: str, inputs: list[int]) -> list[bool]:
    if not 1 <= len(inputs) <= 16 or any(
        type(n) is not int or not 0 <= n <= 1_000_000 for n in inputs
    ):
        raise ValueError("Invalid cents")
    harness = HARNESS
    if hashlib.sha256(harness.encode()).hexdigest() != HARNESS_SHA256:
        raise ValueError("Harness digest mismatch")
    code = load_snapshot(name) + harness
    with TemporaryDirectory() as workspace:
        result = subprocess.run(
            [sys.executable, "-I", "-S", "-c", code, json.dumps(inputs)],
            env={k: os.environ[k] for k in ("SystemRoot",) if k in os.environ},
            cwd=workspace,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            check=True,
            timeout=15,
        )
    values = json.loads(result.stdout)
    if (
        not isinstance(values, list)
        or len(values) != len(inputs)
        or any(type(v) is not bool for v in values)
    ):
        raise RuntimeError("Invalid output")
    return values


def classify(
    base: list[list[bool]], head: list[list[bool]], expected: list[bool] | None
) -> str:
    if any(len(pair) != 2 or pair[0] != pair[1] for pair in (base, head)):
        return "inconclusive"
    rows = base + head + ([] if expected is None else [expected])
    if any(
        not row or len(row) != len(rows[0]) or any(type(v) is not bool for v in row)
        for row in rows
    ):
        return "inconclusive"
    if expected is None:
        return "potential defect" if base != head else "inconclusive"
    if head[0] == expected:
        return "refuted"
    return "verified defect" if base[0] == expected else "inconclusive"


def replay(rule: str | None = "R7-v1") -> dict[str, object]:
    if rule not in RULES:
        raise ValueError("Unknown demonstration rule")
    oracle = RULES[rule]
    expected = list(oracle) if oracle is not None else None
    inputs = [4999, 5000, 5001]
    report: dict[str, object] = {
        "scope": "synthetic shipping fixture only",
        "rule": rule,
        "inputs": inputs,
        "expected": expected,
        "python": sys.version,
        "base_sha256": DIGESTS["base"],
        "head_sha256": DIGESTS["head"],
        "harness_sha256": HARNESS_SHA256,
        "interpreter_sha256": hashlib.sha256(
            Path(sys.executable).read_bytes()
        ).hexdigest(),
        "inputs_sha256": hashlib.sha256(
            json.dumps(inputs, separators=(",", ":")).encode()
        ).hexdigest(),
        "image_sha256": None,
        "limitations": [
            "Local interpreter only",
            "No isolation image or pytest coverage",
        ],
        "classification": "inconclusive",
    }
    for name in DIGESTS:
        load_snapshot(name)
    try:
        base = [execute("base", inputs) for _ in range(2)]
        head = [execute("head", inputs) for _ in range(2)]
    except subprocess.TimeoutExpired:
        return {**report, "error": "fixture timeout"}
    except (json.JSONDecodeError, UnicodeDecodeError, RuntimeError):
        return {**report, "error": "invalid fixture output"}
    except (OSError, subprocess.CalledProcessError):
        return {**report, "error": "fixture execution failed"}
    verdict = classify(base, head, expected)
    return {
        **report,
        "base": base,
        "head": head,
        "classification": verdict,
        "violations_cents": [
            n
            for n, actual, target in zip(inputs, head[0], expected)
            if actual != target
        ]
        if expected is not None
        else None,
    }


if __name__ == "__main__":
    print(json.dumps([replay(rule) for rule in RULES], indent=2))
