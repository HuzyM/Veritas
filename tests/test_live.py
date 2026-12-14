import json
import os
import subprocess
import sys


def test_live_restart_demo() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "backend.demo"],
        env={
            **os.environ,
            "VERITAS_API_URL": os.environ["VERITAS_TEST_URL"],
            "VERITAS_WORKER_URL": os.environ["VERITAS_TEST_URL"],
        },
        capture_output=True,
        timeout=120,
        check=True,
    )
    report = json.loads(result.stdout)
    assert report["classification"] == "verified defect"
    assert report["violations_cents"] == [5000]
    assert report["restart"] and report["resume"] and report["anonymous_denied"]


def test_no_test_credentials_in_demo() -> None:
    from pathlib import Path

    assert "VERITAS_TEST_URL" not in Path("backend/demo.py").read_text()


def test_launcher_controls() -> None:
    from pathlib import Path

    script = Path("Demo.ps1").read_text()
    assert script.index("npipe:////./pipe/dockerDesktopLinuxEngine") < script.index(
        "docker run"
    )
    assert "--pull=never" in script
    assert script.index(".HostConfig.PortBindings") < script.index("docker start")
    assert (
        "rolsuper" in script
        and "pg_auth_members" in script
        and "has_column_privilege" in script
    )
