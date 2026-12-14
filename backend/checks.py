"""Offline aggregate for the reviewed local project only."""

import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from backend.replay import replay


def check_workspace(published: bytes) -> None:
    with TemporaryDirectory() as directory:
        for name in (
            "build.cjs",
            "workspace.css",
            "workspace.js",
            "trace.js",
            "resize.js",
        ):
            shutil.copyfile(Path("prototype", name), Path(directory, name))
        subprocess.run(["node", "build.cjs"], cwd=directory, check=True, timeout=30)
        if Path(directory, "Veritas-Workspace.html").read_bytes() != published:
            raise ValueError("Stale workspace build")


def check_replay() -> None:
    for rule, expected in (
        ("R7-v1", "verified defect"),
        ("R7-v2", "refuted"),
        (None, "potential defect"),
    ):
        if replay(rule)["classification"] != expected:
            raise ValueError(f"Unexpected replay for {rule}")


def main() -> None:
    subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
        check=True,
        timeout=120,
    )
    subprocess.run(["node", "--test", "prototype/*.test.cjs"], check=True, timeout=120)
    check_workspace(Path("prototype/Veritas-Workspace.html").read_bytes())
    check_replay()
    print("PASS offline checks")


if __name__ == "__main__":
    main()
