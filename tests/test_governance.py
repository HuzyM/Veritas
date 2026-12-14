import subprocess
from pathlib import Path

import pytest

from backend.governance import commit, development, guard_push, install, pull_request

BRANCH = "ci/VER-001-engineering-workflow"
TITLE = "ci(repo): validate pull request metadata [VER-001]"


def test_development() -> None:
    assert development(BRANCH) == "VER-001"
    for name in (
        "main",
        "staging",
        "feat/login",
        "feat/VER-001-",
        "ci/VER-001-a/b",
        "fix/VER-002-hello world",
    ):
        with pytest.raises(ValueError):
            development(name)
    for message in (
        "feat(api): add login",
        "fix(api)!: remove expired grants",
        "ci(repo): validate commits (#42)",
    ):
        commit(message)
    for message in (
        "final changes",
        "feat: missing scope",
        "foo(api): add login",
        "fix(api): fixed bugs",
        "fix(api): x\nnot a body",
    ):
        with pytest.raises(ValueError):
            commit(message)


def test_routes() -> None:
    pull_request(BRANCH, "staging", TITLE, True)
    pull_request(
        "fix/VER-002-retry",
        "staging",
        "fix(worker): retry lost claims [VER-002]",
        False,
    )
    for args in [
        (BRANCH, "main", TITLE, True),
        (BRANCH, "staging", "oops", True),
        (BRANCH, "staging", TITLE.replace("001", "009"), True),
        ("staging", "main", "release: v1.2.3", False),
        ("staging", "main", "release: v1.2", True),
    ]:
        with pytest.raises(ValueError):
            pull_request(*args)
    with pytest.raises(ValueError, match="verification"):
        pull_request("staging", "main", "release: v1.2.3", True)


def test_hooks(tmp_path: Path) -> None:
    def git(*args: str) -> int:
        return subprocess.run(
            [
                "git",
                "-C",
                str(tmp_path),
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                *args,
            ],
            capture_output=True,
            check=False,
        ).returncode

    assert git("init", "-b", "main") == 0
    install(tmp_path)
    assert git("commit", "--allow-empty", "-m", "ci(repo): add checks") != 0
    assert git("switch", "-c", BRANCH) == 0
    assert git("commit", "--allow-empty", "-m", "wip") != 0
    assert git("commit", "--allow-empty", "-m", "ci(repo): add checks") == 0
    for name in ("main", "staging", "tags/v1", "other"):
        with pytest.raises(ValueError):
            guard_push("refs/heads/" + name)
    guard_push("refs/heads/" + BRANCH)


def test_event_ranges(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import json

    from backend import governance

    path = tmp_path / "event.json"
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(path))
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    path.write_text(
        json.dumps(
            {
                "pull_request": {
                    "head": {"ref": BRANCH, "repo": {"id": 1}, "sha": "a" * 40},
                    "base": {"ref": "staging", "repo": {"id": 1}, "sha": "b" * 40},
                    "title": TITLE,
                }
            }
        )
    )
    monkeypatch.setattr(
        governance,
        "git",
        lambda *args: "ci(repo): validate checks\0\nfix(repo): handle forks\0",
    )
    governance.event()
    for invalid in ("", "wip\0", "ci(repo): check commits\0\nwip\0"):
        monkeypatch.setattr(governance, "git", lambda *args, result=invalid: result)
        with pytest.raises(ValueError):
            governance.event()


def test_initial_staging_history(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import json

    from backend import governance

    path = tmp_path / "event.json"
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(path))
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    path.write_text(
        json.dumps({"ref": "refs/heads/staging", "before": "0" * 40, "after": "a" * 40})
    )
    calls: list[tuple[str, ...]] = []

    def git(*args: str) -> str:
        calls.append(args)
        return "ci(repo): add staging checks"

    monkeypatch.setattr(governance, "git", git)
    governance.event()
    assert calls == [("log", "-1", "--format=%B", "a" * 40)]
    monkeypatch.setattr(governance, "git", lambda *args: "wip")
    with pytest.raises(ValueError):
        governance.event()


def test_staging_single_parent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import json

    from backend import governance

    path = tmp_path / "event.json"
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(path))
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    before = "a" * 40
    after = "b" * 40
    path.write_text(
        json.dumps({"ref": "refs/heads/staging", "before": before, "after": after})
    )
    for parents in (before + " " + "c" * 40, "c" * 40, before):

        def history(*args: str, value: str = parents) -> str:
            return value if "--format=%P" in args else "ci(repo): add checks"

        monkeypatch.setattr(governance, "git", history)
        if parents == before:
            governance.event()
        else:
            with pytest.raises(ValueError):
                governance.event()
