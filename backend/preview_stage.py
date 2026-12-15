"""Prepare from an independently checked staging push. Serve the last good local site."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from backend import preview
from backend.release import build, git, read_bundle, write_record
from backend.web import _regular

REPO = "HuzyM/Veritas"
JOBS = {"verify", "windows", "database", "aggregate", "candidate"}
STATE = Path("reports/preview")


def verify_run(run: dict[str, Any], sha: str) -> None:
    if (
        run["headSha"] != sha
        or run["headBranch"] != "staging"
        or run["event"] != "push"
        or run["workflowName"] != "Veritas checks"
        or run["conclusion"] != "success"
        or {job["name"] for job in run["jobs"]} != JOBS
        or len(run["jobs"]) != len(JOBS)
        or any(job["conclusion"] != "success" for job in run["jobs"])
    ):
        raise ValueError("Missing successful staging checks for this commit")


def inventory(site: Path) -> dict[str, str]:
    dist = site / "web/dist"
    for folder in (site, site / "examples", site / "web", dist, dist / "assets"):
        _regular(folder, directory=True)
    files = [
        site / "examples/phase2.json",
        dist / "index.html",
        *(dist / "assets").iterdir(),
    ]
    hashes = {}
    for path in files:
        _regular(path)
        if path.stat().st_size > 4_194_304:
            raise ValueError("Unexpected preview file size")
        hashes[path.relative_to(site).as_posix()] = hashlib.sha256(
            path.read_bytes()
        ).hexdigest()
    return hashes


def publish(state: Path, site: Path, sha: str, check: Callable[[], None]) -> None:
    before = inventory(site)
    check()
    if inventory(site) != before:
        raise ValueError("Preview changed during verification")
    write_record(
        state / "active.json", {"site": site.name, "revision": sha, "files": before}
    )


def active(state: Path) -> tuple[Path, str]:
    record = json.loads((state / "active.json").read_text())
    name, sha = record["site"], record["revision"]
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", name) or not re.fullmatch(
        "[a-f0-9]{40}", sha
    ):
        raise ValueError("Invalid local preview reference")
    site = state / name
    if inventory(site) != record["files"]:
        raise ValueError("Preview contents changed")
    return site, sha


def staging_head() -> str:
    return subprocess.check_output(
        ["gh", "api", f"repos/{REPO}/git/ref/heads/staging", "--jq", ".object.sha"],
        text=True,
        timeout=30,
    ).strip()


def prepare(run_id: int) -> None:
    root = Path.cwd()
    sha = git(root, "rev-parse", "HEAD").decode().strip()
    if sha != staging_head() or git(
        root, "status", "--porcelain", "--untracked-files=normal"
    ):
        raise ValueError("Use a clean checkout of the current verified staging commit")
    result = subprocess.check_output(
        [
            "gh",
            "run",
            "view",
            str(run_id),
            "--repo",
            REPO,
            "--json",
            "headSha,headBranch,event,workflowName,conclusion,jobs",
        ],
        timeout=60,
    )
    verify_run(json.loads(result), sha)
    state = STATE.resolve()
    state.mkdir(parents=True, exist_ok=True)
    site = Path(tempfile.mkdtemp(prefix="site-", dir=state))
    hosted = site / "hosted"
    subprocess.run(
        [
            "gh",
            "run",
            "download",
            str(run_id),
            "--repo",
            REPO,
            "--name",
            "source-" + sha,
            "--dir",
            str(hosted),
        ],
        check=True,
        timeout=90,
    )
    manifest, _ = read_bundle(hosted)
    local = site / "local"
    if manifest != build(root, local, manifest.version) or manifest.commit != sha:
        raise ValueError("Staging source differs from committed tree")
    # Extract only the locally reconstructed allowlisted archive after exact comparison.
    with zipfile.ZipFile(local / "source.zip") as archive:
        archive.extractall(site)
    env = {
        k: os.environ[k]
        for k in (
            "SystemRoot",
            "PATH",
            "TEMP",
            "TMP",
            "USERPROFILE",
            "LOCALAPPDATA",
            "APPDATA",
            "ComSpec",
            "PATHEXT",
        )
        if k in os.environ
    }
    subprocess.run(
        [
            "pnpm.cmd",
            "install",
            "--frozen-lockfile",
            "--offline",
            "--ignore-scripts",
            "--store-dir",
            str(root / ".pnpm-store"),
        ],
        cwd=site,
        env=env,
        check=True,
        timeout=120,
    )
    env["VITE_STAGING_REVISION"] = sha
    subprocess.run(
        ["pnpm.cmd", "run", "build"], cwd=site, env=env, check=True, timeout=120
    )

    def check() -> None:
        subprocess.run(
            [sys.executable, "-m", "backend.preview_check", sha],
            cwd=site,
            env=env,
            check=True,
            timeout=90,
        )
        if staging_head() != sha:
            raise ValueError("Staging moved during preview checks")

    publish(state, site, sha, check)
    print("Verified local preview", sha)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", type=int, metavar="STAGING_RUN")
    args = parser.parse_args()
    if args.prepare is not None:
        prepare(args.prepare)
        return
    site, sha = active(STATE)
    print("Read-only preview", sha, preview.ORIGIN)
    preview.main(["--revision", sha], site=site)


if __name__ == "__main__":
    main()
