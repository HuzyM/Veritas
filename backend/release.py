"""Build a committed-source bundle and rehearse promotion without external effects."""

import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import tempfile
import time
import tomllib
import uuid
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Self

from backend.secret_check import suspicious

MAX_ARTIFACT = 16 * 1024 * 1024
MAX_FILES = 256
APPROVAL_SECONDS = 900
VERSION = re.compile(r"v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)")
GIT_ID = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
CHECKSUM = re.compile(r"[0-9a-f]{64}")
SOURCE = re.compile(
    r"web/[a-zA-Z0-9_-]+\.(?:tsx?|css)|"
    r"(?:backend|migrations|fixtures/demo)/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+\.py"
)
ROOT_FILES = {
    "examples/phase2.json",
    "tests/preview.mjs",
    "eslint.config.mjs",
    "package.json",
    "pnpm-lock.yaml",
    "pnpm-workspace.yaml",
    "web/index.html",
    "web/tsconfig.json",
    "Demo.ps1",
    "alembic.ini",
    "pyproject.toml",
    "uv.lock",
    "prototype/Veritas-Workspace.html",
}


class ReleaseError(ValueError):
    pass


@dataclass(frozen=True)
class Manifest:
    version: str
    commit: str
    tree: str
    sha256: str

    @classmethod
    def parse(cls, record: object) -> Self:
        match record:
            case {
                "version": str(version),
                "commit": str(commit),
                "tree": str(tree),
                "sha256": str(checksum),
                **extra,
            } if not extra:
                if all(
                    (
                        VERSION.fullmatch(version),
                        GIT_ID.fullmatch(commit),
                        GIT_ID.fullmatch(tree),
                        CHECKSUM.fullmatch(checksum),
                    )
                ):
                    return cls(version, commit, tree, checksum)
        raise ReleaseError("Invalid release manifest")


def git(repo: Path, *args: str) -> bytes:
    return subprocess.check_output(
        ["git", *args],
        cwd=repo,
        timeout=15,
        env={
            **os.environ,
            "GIT_NO_REPLACE_OBJECTS": "1",
            "GIT_NO_LAZY_FETCH": "1",
            "GIT_ALLOW_PROTOCOL": "",
        },
    )


def build(repo: Path, output: Path, version: str) -> Manifest:
    if len(version) > 40 or not VERSION.fullmatch(version):
        raise ReleaseError("Expected a stable release version such as v1.2.3")
    commit = git(repo, "rev-parse", "--verify", "HEAD^{commit}").decode("ascii").strip()
    tree = git(repo, "rev-parse", f"{commit}^{{tree}}").decode("ascii").strip()
    entries = git(repo, "ls-tree", "-rlz", tree).rstrip(b"\0").split(b"\0")
    archive_bytes = io.BytesIO()
    total = count = 0
    with zipfile.ZipFile(archive_bytes, "w") as archive:
        for entry in entries:
            if not entry:
                continue
            metadata, path_bytes = entry.split(b"\t", 1)
            path = path_bytes.decode("utf-8", errors="surrogateescape")
            if path not in ROOT_FILES and not SOURCE.fullmatch(path):
                continue
            mode, kind, blob, size = metadata.split()
            if mode not in (b"100644", b"100755") or kind != b"blob":
                raise ReleaseError("Release scope contains a non-regular Git entry")
            total += int(size)
            count += 1
            if total > MAX_ARTIFACT or count > MAX_FILES:
                raise ReleaseError("Release scope exceeds bundle limits")
            content = git(repo, "cat-file", "blob", blob.decode("ascii"))
            if path == "pyproject.toml":
                try:
                    declared = tomllib.loads(content.decode("utf-8"))["project"][
                        "version"
                    ]
                except (KeyError, TypeError, ValueError) as exc:
                    raise ReleaseError("Missing or invalid project version") from exc
                if version != "v" + str(declared):
                    raise ReleaseError(
                        "Release version differs from committed project version"
                    )
            if suspicious(content):
                raise ReleaseError(
                    "Possible credential in release source. Review privately."
                )
            info = zipfile.ZipInfo(path)
            info.create_system = 3
            info.external_attr = int(mode, 8) << 16
            archive.writestr(info, content)
        if "pyproject.toml" not in archive.namelist():
            raise ReleaseError("Missing committed project version")
    artifact = archive_bytes.getvalue()
    if count == 0 or len(artifact) > MAX_ARTIFACT:
        raise ReleaseError("Release scope is empty or exceeds bundle limits")
    manifest = Manifest(version, commit, tree, hashlib.sha256(artifact).hexdigest())
    try:
        output.mkdir()
    except FileExistsError as error:
        raise ReleaseError("Release bundle output already exists") from error
    (output / "source.zip").write_bytes(artifact)
    write_record(output / "manifest.json", asdict(manifest))
    return manifest


def read_record(path: Path) -> object:
    try:
        with path.open("rb") as file:
            record = file.read(4097)
        if len(record) > 4096:
            raise ReleaseError("Release record exceeds size limit")
        return json.loads(record)
    except FileNotFoundError:
        return None
    except (UnicodeError, json.JSONDecodeError, RecursionError) as error:
        raise ReleaseError("Invalid release record") from error


def write_record(path: Path, record: object) -> None:
    replace_bytes(path, (json.dumps(record, sort_keys=True) + "\n").encode("utf-8"))


def replace_bytes(path: Path, data: bytes) -> None:
    pending = path.with_suffix(".pending")
    pending.write_bytes(data)
    pending.replace(path)


def checked_artifact(path: Path, manifest: Manifest) -> bytes:
    try:
        with path.open("rb") as file:
            artifact = file.read(MAX_ARTIFACT + 1)
    except FileNotFoundError as error:
        raise ReleaseError("Missing release artifact") from error
    if (
        len(artifact) > MAX_ARTIFACT
        or hashlib.sha256(artifact).hexdigest() != manifest.sha256
    ):
        raise ReleaseError("Release artifact checksum mismatch")
    return artifact


def read_bundle(bundle: Path) -> tuple[Manifest, bytes]:
    manifest = Manifest.parse(read_record(bundle / "manifest.json"))
    return manifest, checked_artifact(bundle / "source.zip", manifest)


class Rehearsal:
    """Trusted local state for simulated staging and production, never a deployer."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.staging = root / "staging"
        self.production = root / "production"
        self.lock = root / "lock"
        self.approval = root / "approval.json"
        self.verified = self.staging / "verified.json"
        self.active_record = self.production / "active.json"
        self.installed = self.production / "installed.zip"

    @contextmanager
    def exclusive(self) -> Iterator[None]:
        self.root.mkdir(exist_ok=True)
        try:
            self.lock.mkdir()
        except FileExistsError as error:
            raise ReleaseError("Release rehearsal is busy") from error
        try:
            self.staging.mkdir(exist_ok=True)
            self.production.mkdir(exist_ok=True)
            yield
        finally:
            self.lock.rmdir()

    def stage(self, bundle: Path, *, healthy: bool) -> None:
        with self.exclusive():
            self.approval.unlink(missing_ok=True)
            self.verified.unlink(missing_ok=True)
            manifest, artifact = read_bundle(bundle)
            (self.staging / "source.zip").write_bytes(artifact)
            if healthy:
                write_record(self.verified, asdict(manifest))

    def require_verification(self, manifest: Manifest) -> None:
        if read_record(self.verified) != asdict(manifest):
            raise ReleaseError("Missing matching staging verification")
        checked_artifact(self.staging / "source.zip", manifest)

    def approve(self, bundle: Path, *, now: int | None = None) -> str:
        with self.exclusive():
            manifest, _ = read_bundle(bundle)
            self.require_verification(manifest)
            token = uuid.uuid4().hex
            write_record(
                self.approval,
                {
                    "candidate": asdict(manifest),
                    "token": token,
                    "issued": clock(now),
                },
            )
            return token

    def active(self) -> Manifest | None:
        record = read_record(self.active_record)
        if record is None:
            if self.installed.exists():
                raise ReleaseError(
                    "Production rehearsal has an incomplete installation"
                )
            return None
        manifest = Manifest.parse(record)
        checked_artifact(self.production / f"{manifest.sha256}.zip", manifest)
        checked_artifact(self.installed, manifest)
        return manifest

    def promote(
        self,
        bundle: Path,
        *,
        source: str,
        target: str,
        commit: str,
        tree: str,
        approval: str,
        now: int | None = None,
        healthy: bool = True,
    ) -> str:
        with self.exclusive():
            if (source, target) != ("staging", "main"):
                raise ReleaseError("Release must use staging to main")
            manifest, artifact = read_bundle(bundle)
            if (manifest.commit, manifest.tree) != (commit, tree):
                raise ReleaseError("Release source commit or resulting tree changed")
            self.require_verification(manifest)
            record = read_record(self.approval)
            valid = False
            match record:
                case {
                    "candidate": candidate,
                    "token": str(token),
                    "issued": int(issued),
                }:
                    valid = (
                        type(issued) is int
                        and candidate == asdict(manifest)
                        and token == approval
                        and 0 <= clock(now) - issued < APPROVAL_SECONDS
                    )
            if not valid:
                raise ReleaseError("Missing, mismatched or stale approval")
            previous = self.active()
            self.approval.unlink()
            destination = self.production / f"{manifest.sha256}.zip"
            if destination.exists():
                checked_artifact(destination, manifest)
            else:
                replace_bytes(destination, artifact)
            replace_bytes(self.installed, artifact)
            checked_artifact(self.installed, manifest)
            if healthy:
                write_record(self.active_record, asdict(manifest))
                return "healthy"
            if previous is None:
                self.installed.unlink()
                return "failed"
            retained = checked_artifact(
                self.production / f"{previous.sha256}.zip", previous
            )
            replace_bytes(self.installed, retained)
            checked_artifact(self.installed, previous)
            return "rolled-back"


def clock(now: int | None) -> int:
    return int(time.time()) if now is None else now


def run_rehearsal(bundle: Path, previous: Path | None, *, healthy: bool) -> int:
    with tempfile.TemporaryDirectory(prefix="veritas-release-") as root:
        rehearsal = Rehearsal(Path(root))

        def promote(candidate: Path, health: bool) -> str:
            manifest, _ = read_bundle(candidate)
            rehearsal.stage(candidate, healthy=True)
            approval = rehearsal.approve(candidate)
            return rehearsal.promote(
                candidate,
                source="staging",
                target="main",
                commit=manifest.commit,
                tree=manifest.tree,
                approval=approval,
                healthy=health,
            )

        if previous is not None:
            promote(previous, True)
        outcome = promote(bundle, healthy)
        active = rehearsal.active()
        print(
            json.dumps(
                {
                    "simulation": True,
                    "outcome": outcome,
                    "active": asdict(active) if active else None,
                },
                sort_keys=True,
            )
        )
        return 0 if outcome == "healthy" else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build_parser = commands.add_parser("build")
    build_parser.add_argument("output", type=Path)
    build_parser.add_argument("--version", required=True)
    rehearse_parser = commands.add_parser("rehearse")
    rehearse_parser.add_argument("bundle", type=Path)
    rehearse_parser.add_argument("--previous", type=Path)
    rehearse_parser.add_argument("--fail-health", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "build":
            print(
                json.dumps(
                    asdict(build(Path.cwd(), args.output, args.version)), sort_keys=True
                )
            )
            return 0
        return run_rehearsal(args.bundle, args.previous, healthy=not args.fail_health)
    except (ReleaseError, OSError, subprocess.SubprocessError) as error:
        parser.exit(2, f"Release rehearsal refused: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
