"""Repository-local hooks and CI metadata checks. No external dependencies."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

TYPES = "feat|fix|refactor|test|docs|chore|ci|build|perf"
BRANCH = re.compile(rf"(?:{TYPES}|hotfix)/(VER-[0-9]{{3,}})-[a-z0-9]+(?:-[a-z0-9]+)*")
SUBJECT = re.compile(rf"(?:{TYPES}|style|revert)\([a-z0-9][a-z0-9._/-]*\)!?: ([^\s].*)")
VERSION = r"(?:0|[1-9][0-9]*)"


def development(name: str) -> str:
    match = BRANCH.fullmatch(name)
    if not match:
        raise ValueError("Use a task branch such as fix/VER-002-token-expiry")
    return match.group(1)


def commit(message: str) -> None:
    lines = message.splitlines()
    title = lines[0] if lines else ""
    match = SUBJECT.fullmatch(title)
    if (
        not match
        or title.strip() != title
        or len(title) > 100
        or match[1].casefold()
        in {"fixed bugs", "updated stuff", "final changes", "wip"}
        or (len(lines) > 1 and lines[1].strip())
    ):
        raise ValueError(
            "Use type(scope): imperative summary, then a blank line before a body"
        )


def guard_push(ref: str) -> None:
    if not ref.startswith("refs/heads/"):
        raise ValueError("Only task branch pushes are allowed")
    development(ref.removeprefix("refs/heads/"))


def pull_request(source: str, target: str, title: str, same_repo: bool) -> None:
    if target == "main":
        if (
            not same_repo
            or source != "staging"
            or not re.fullmatch(rf"release: v{VERSION}\.{VERSION}\.{VERSION}", title)
        ):
            raise ValueError(
                "Require same-repository staging to main and release: vX.Y.Z"
            )
        raise ValueError(
            "Trusted staging verification unavailable. Production releases are blocked."
        )
    if target != "staging":
        raise ValueError("Target staging for development")
    suffix = f" [{development(source)}]"
    if not title.endswith(suffix) or len(title.splitlines()) != 1:
        raise ValueError(
            "Append the matching [VER-001] ticket to a single-line PR title"
        )
    commit(title.removesuffix(suffix))


def git(*args: str) -> str:
    return (
        subprocess.check_output(["git", *args], timeout=30).decode("utf-8").rstrip("\n")
    )


def event() -> None:
    kind = os.environ["GITHUB_EVENT_NAME"]
    payload = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    if kind == "pull_request":
        pr = payload["pull_request"]
        head, base = pr["head"], pr["base"]
        pull_request(
            head["ref"],
            base["ref"],
            pr["title"],
            head["repo"]["id"] == base["repo"]["id"],
        )
        start, end = base["sha"], head["sha"]
    elif kind == "push":
        if payload["ref"] == "refs/heads/main":
            raise ValueError("No trusted release verification provider configured")
        if payload["ref"] != "refs/heads/staging":
            raise ValueError("Unexpected integration branch")
        start, end = payload["before"], payload["after"]
        if start == "0" * 40:
            if not re.fullmatch("[a-f0-9]{40}", end):
                raise ValueError("Invalid initial tip")
            commit(git("log", "-1", "--format=%B", end))
            return
    else:
        raise ValueError("Unsupported verification event")
    if not all(re.fullmatch("[0-9a-f]{40}", sha) for sha in (start, end)):
        raise ValueError("Invalid commit range")
    if kind == "push" and git("log", "-1", "--format=%P", end) != start:
        raise ValueError("Staging must advance by a single one-parent squash commit")
    messages = git("log", "--no-merges", "--format=%B%x00", f"{start}..{end}")
    if not messages.strip("\0\n "):
        raise ValueError("Expected at least one development commit")
    for message in messages.split("\0"):
        if message.strip():
            commit(message.lstrip("\n"))


def install(root: Path) -> None:
    if (
        subprocess.run(
            ["git", "-C", str(root), "config", "--get", "core.hooksPath"],
            capture_output=True,
            check=False,
        ).returncode
        != 1
    ):
        raise ValueError("Review existing hook configuration first")
    hooks = root / ".git" / "hooks"
    if (
        not (root / ".git" / "HEAD").is_file()
        or hooks.is_symlink()
        or hooks.is_junction()
    ):
        raise ValueError("Install from the primary checkout")
    hooks.mkdir(exist_ok=True)
    files = {"veritas.py": Path(__file__).read_bytes()}
    for name in ("commit-msg", "pre-push"):
        files[name] = (
            '#!/bin/sh\nexec python -I -S "$(dirname "$0")/veritas.py" '
            + name
            + ' "$@"\n'
        ).encode()
    for name, data in files.items():
        path = hooks / name
        if path.is_symlink() or (path.exists() and path.read_bytes() != data):
            raise ValueError(
                "Existing hook differs. Review and preserve it before installing."
            )
    for name, data in files.items():
        path = hooks / name
        if not path.exists():
            with path.open("xb") as stream:
                stream.write(data)
            path.chmod(0o755)


def main() -> None:
    match sys.argv[1]:
        case "install":
            install(Path.cwd())
        case "commit-msg":
            development(git("branch", "--show-current"))
            commit(Path(sys.argv[2]).read_text(encoding="utf-8"))
        case "pre-push":
            for line in sys.stdin:
                local, sha, remote, old = line.split()
                guard_push(remote)
                if local != remote or sha == "0" * 40:
                    raise ValueError("Push only matching task branches")
                if old != "0" * 40:
                    git("merge-base", "--is-ancestor", old, sha)
        case "event":
            event()
        case _:
            raise ValueError("Use install or event")


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        raise SystemExit(str(error)) from None
