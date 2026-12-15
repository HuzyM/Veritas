import json
import os
import subprocess
import sys

import pytest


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
    assert "127.0.0.1::5432" in script
    assert script.index(".HostConfig.PortBindings") < script.index("docker start")
    assert (
        "rolsuper" in script
        and "pg_auth_members" in script
        and "has_column_privilege" in script
    )


@pytest.mark.skipif(sys.platform != "win32", reason="Windows launcher")
@pytest.mark.parametrize(
    ("binding", "expected"),
    [
        ("127.0.0.1:45678", "ready"),
        ("0.0.0.0:45678", "Unexpected database port"),
        ("127.0.0.1:65536", "Unexpected database port"),
        ("127.0.0.1:0", "Unexpected database port"),
        ("127.0.0.1:45678,0.0.0.0:5432", "Unexpected database port"),
    ],
)
def test_launcher_binding(binding: str, expected: str) -> None:
    result = subprocess.run(
        [
            "pwsh",
            "-NoProfile",
            "-Command",
            """
function docker {
    switch ($args[0]) {
        context {
            if ($args[1] -eq 'show') { 'desktop-linux' }
            else { 'npipe:////./pipe/dockerDesktopLinuxEngine' }
        }
        ps { $name }
        inspect {
            if ($args -match 'Config.Image') { $image }
            elseif ($args -match 'PortBindings') {
                '{"5432/tcp":[{"HostIp":"127.0.0.1","HostPort":""}]}'
            }
            else { 'true' }
        }
        port { $env:TEST_BINDING.Split(',') }
        exec { throw 'ready' }
        default { throw 'unexpected Docker operation' }
    }
}
try { & ./Demo.ps1 -TestSuite } catch { $_.Exception.Message }
""",
        ],
        env={**os.environ, "TEST_BINDING": binding, "DOCKER_HOST": ""},
        capture_output=True,
        text=True,
        check=True,
        timeout=20,
    )
    assert result.stdout.strip().rstrip(".") == expected


def test_decision_privilege_drift() -> None:
    from pathlib import Path

    launcher = Path("Demo.ps1").read_text()
    assert (
        "has_any_column_privilege('veritas_api','review_decision','UPDATE')" in launcher
    )
    assert (
        "has_table_privilege('veritas_worker','review_decision','DELETE,TRUNCATE')"
        in launcher
    )


def test_intake_grant_drift() -> None:
    from pathlib import Path

    script = Path("Demo.ps1").read_text()
    assert "has_any_column_privilege('veritas_api', t, 'UPDATE')" in script
    assert (
        "has_any_column_privilege('veritas_worker', t, 'SELECT,INSERT,UPDATE')"
        in script
    )
    assert "has_table_privilege('veritas_worker', t, 'DELETE,TRUNCATE')" in script
