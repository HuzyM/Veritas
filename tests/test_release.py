import subprocess
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest

from backend.release import Rehearsal, ReleaseError, build


def git(repo: Path, *args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=repo, text=True).strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q", "-b", "staging")
    git(root, "config", "user.name", "Release fixture")
    git(root, "config", "user.email", "release@example.invalid")
    (root / "pyproject.toml").write_text('[project]\nversion="1.2.3"')
    (root / "backend").mkdir()
    (root / "backend" / "api.py").write_bytes(b"version = 1\n")
    (root / "backend" / ".env.local").write_text("tracked placeholder")
    git(root, "add", ".")
    git(root, "commit", "-qm", "fixture")
    return root


def test_build_uses_exact_tracked_head_and_is_reproducible(
    repo: Path, tmp_path: Path
) -> None:
    (repo / "backend" / "api.py").write_bytes(b"uncommitted change\n")
    (repo / "backend" / "local.py").write_bytes(b"untracked file\n")
    first, second = tmp_path / "first", tmp_path / "second"
    manifest = build(repo, first, "v1.2.3")
    assert build(repo, second, "v1.2.3") == manifest
    assert manifest.commit == git(repo, "rev-parse", "HEAD")
    assert manifest.tree == git(repo, "rev-parse", "HEAD^{tree}")
    assert (first / "source.zip").read_bytes() == (second / "source.zip").read_bytes()
    with zipfile.ZipFile(first / "source.zip") as archive:
        assert archive.namelist() == ["backend/api.py", "pyproject.toml"]
        assert archive.read("backend/api.py") == b"version = 1\n"
    with pytest.raises(ReleaseError, match="already exists"):
        build(repo, first, "v1.2.3")


def test_build_rejects_recognizable_credential_in_scoped_blob(
    repo: Path, tmp_path: Path
) -> None:
    (repo / "backend" / "api.py").write_bytes(b"prefix = 'ghp_" + b"x" * 35 + b"'\n")
    git(repo, "add", "backend/api.py")
    git(repo, "commit", "-qm", "synthetic credential fixture")
    output = tmp_path / "bundle"
    with pytest.raises(ReleaseError, match="Possible credential"):
        build(repo, output, "v1.2.3")
    assert not output.exists()


def test_release_rejects_missing_or_failed_verification(
    repo: Path, tmp_path: Path
) -> None:
    bundle = tmp_path / "bundle"
    build(repo, bundle, "v1.2.3")
    rehearsal = Rehearsal(tmp_path / "state")
    with pytest.raises(ReleaseError, match="verification"):
        rehearsal.approve(bundle, now=10)
    rehearsal.stage(bundle, healthy=True)
    rehearsal.stage(bundle, healthy=False)
    with pytest.raises(ReleaseError, match="verification"):
        rehearsal.approve(bundle, now=10)


def test_release_rejects_wrong_route_identity_expired_or_reused_approval(
    repo: Path, tmp_path: Path
) -> None:
    bundle = tmp_path / "bundle"
    manifest = build(repo, bundle, "v1.2.3")
    rehearsal = Rehearsal(tmp_path / "state")
    rehearsal.stage(bundle, healthy=True)
    approval = rehearsal.approve(bundle, now=10)

    def promote(**changes: str | int) -> str:
        args: dict[str, str | int] = {
            "source": "staging",
            "target": "main",
            "commit": manifest.commit,
            "tree": manifest.tree,
            "approval": approval,
            "now": 10,
        }
        args.update(changes)
        return rehearsal.promote(
            bundle,
            source=str(args["source"]),
            target=str(args["target"]),
            commit=str(args["commit"]),
            tree=str(args["tree"]),
            approval=str(args["approval"]),
            now=int(args["now"]),
        )

    for change in (
        {"source": "feature"},
        {"target": "staging"},
        {"commit": "0" * 40},
        {"tree": "0" * 40},
        {"approval": "pretended-local-approval"},
        {"now": 9},
        {"now": 910},
    ):
        with pytest.raises(ReleaseError):
            promote(**change)
    assert promote() == "healthy"
    with pytest.raises(ReleaseError, match="approval"):
        promote()


def test_changed_bytes_cannot_promote(repo: Path, tmp_path: Path) -> None:
    bundle = tmp_path / "bundle"
    manifest = build(repo, bundle, "v1.2.3")
    rehearsal = Rehearsal(tmp_path / "state")
    rehearsal.stage(bundle, healthy=True)
    approval = rehearsal.approve(bundle, now=10)
    with (bundle / "source.zip").open("ab") as archive:
        archive.write(b"changed bytes")
    with pytest.raises(ReleaseError, match="checksum"):
        rehearsal.promote(
            bundle,
            source="staging",
            target="main",
            commit=manifest.commit,
            tree=manifest.tree,
            approval=approval,
            now=10,
        )


def test_staging_copy_must_match_approved_artifact(repo: Path, tmp_path: Path) -> None:
    bundle = tmp_path / "bundle"
    manifest = build(repo, bundle, "v1.2.3")
    state = tmp_path / "state"
    rehearsal = Rehearsal(state)
    rehearsal.stage(bundle, healthy=True)
    approval = rehearsal.approve(bundle, now=10)
    (state / "staging" / "source.zip").write_bytes(b"wrong bytes")
    with pytest.raises(ReleaseError, match="checksum"):
        rehearsal.promote(
            bundle,
            source="staging",
            target="main",
            commit=manifest.commit,
            tree=manifest.tree,
            approval=approval,
            now=10,
        )
    assert rehearsal.active() is None


def test_concurrent_promotion_consumes_approval_once(
    repo: Path, tmp_path: Path
) -> None:
    bundle = tmp_path / "bundle"
    manifest = build(repo, bundle, "v1.2.3")
    state = tmp_path / "state"
    rehearsal = Rehearsal(state)
    rehearsal.stage(bundle, healthy=True)
    approval = rehearsal.approve(bundle, now=10)
    callers = Barrier(3)

    def promote(_: int) -> str:
        callers.wait(timeout=10)
        try:
            return Rehearsal(state).promote(
                bundle,
                source="staging",
                target="main",
                commit=manifest.commit,
                tree=manifest.tree,
                approval=approval,
                now=10,
            )
        except ReleaseError as error:
            assert "approval" in str(error) or "busy" in str(error)
            return "denied"

    with ThreadPoolExecutor(max_workers=3) as executor:
        assert sorted(executor.map(promote, range(3))) == [
            "denied",
            "denied",
            "healthy",
        ]


def test_failed_health_restores_previous_artifact_not_current_staging(
    repo: Path, tmp_path: Path
) -> None:
    state = tmp_path / "state"
    rehearsal = Rehearsal(state)
    previous, candidate = tmp_path / "previous", tmp_path / "candidate"
    prior = build(repo, previous, "v1.2.3")
    previous_bytes = (previous / "source.zip").read_bytes()
    rehearsal.stage(previous, healthy=True)
    first_approval = rehearsal.approve(previous, now=10)
    assert (
        rehearsal.promote(
            previous,
            source="staging",
            target="main",
            commit=prior.commit,
            tree=prior.tree,
            approval=first_approval,
            now=10,
        )
        == "healthy"
    )

    (repo / "backend" / "api.py").write_bytes(b"version = 2\n")
    git(repo, "add", "backend/api.py")
    (repo / "pyproject.toml").write_text('[project]\nversion="1.2.4"')
    git(repo, "add", "pyproject.toml")
    git(repo, "commit", "-qm", "second fixture")
    current = build(repo, candidate, "v1.2.4")
    rehearsal.stage(candidate, healthy=True)
    assert rehearsal.active() == prior
    next_approval = rehearsal.approve(candidate, now=20)
    assert (
        rehearsal.promote(
            candidate,
            source="staging",
            target="main",
            commit=current.commit,
            tree=current.tree,
            approval=next_approval,
            now=20,
            healthy=False,
        )
        == "rolled-back"
    )
    assert rehearsal.active() == prior
    assert (state / "production" / f"{prior.sha256}.zip").read_bytes() == previous_bytes
    assert (state / "production" / "installed.zip").read_bytes() == previous_bytes


def test_failed_first_install_leaves_production_empty(
    repo: Path, tmp_path: Path
) -> None:
    bundle = tmp_path / "bundle"
    manifest = build(repo, bundle, "v1.2.3")
    state = tmp_path / "state"
    rehearsal = Rehearsal(state)
    rehearsal.stage(bundle, healthy=True)
    approval = rehearsal.approve(bundle, now=10)
    assert (
        rehearsal.promote(
            bundle,
            source="staging",
            target="main",
            commit=manifest.commit,
            tree=manifest.tree,
            approval=approval,
            now=10,
            healthy=False,
        )
        == "failed"
    )
    assert rehearsal.active() is None
    assert not (state / "production" / "installed.zip").exists()


def test_committed_version(repo: Path, tmp_path: Path) -> None:
    config = repo / "pyproject.toml"
    config.write_text('[project]\nversion="2.0.0"')
    with pytest.raises(ReleaseError, match="version"):
        build(repo, tmp_path / "invalid", "v2.0.0")
    assert build(repo, tmp_path / "valid", "v1.2.3").version == "v1.2.3"


def test_missing_committed_metadata(repo: Path, tmp_path: Path) -> None:
    config = repo / "pyproject.toml"
    git(repo, "rm", "--cached", "pyproject.toml")
    git(repo, "commit", "-qm", "test(repo): omit release metadata")
    config.write_text('[project]\nversion="1.2.3"')
    output = tmp_path / "missing"
    with pytest.raises(ReleaseError, match="version"):
        build(repo, output, "v1.2.3")
    assert not output.exists()


def test_client_source_bundle(repo: Path, tmp_path: Path) -> None:
    (repo / "web").mkdir()
    for name in ("web/index.html", "web/main.tsx", "web/.env", "pnpm-lock.yaml"):
        (repo / name).write_text("sample")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "client fixture")
    build(repo, tmp_path / "bundle", "v1.2.3")
    with zipfile.ZipFile(tmp_path / "bundle" / "source.zip") as archive:
        assert {"web/index.html", "web/main.tsx", "pnpm-lock.yaml"} <= set(
            archive.namelist()
        )
        assert "web/.env" not in archive.namelist()
