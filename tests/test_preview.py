"""Behavioral checks for the loopback-only preview."""

import getpass
import json
import re
import ssl
from pathlib import Path

import pytest
import uvicorn
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend import preview
from backend.api import StoreProtocol, create_app
from backend.store import digest

PASSWORD = "local dummy owner secret for preview tests"
REVISION = "2" * 40
ORIGIN = "https://127.0.0.1:18444"
HEADERS = {"Origin": ORIGIN}


@pytest.fixture
def preview_layout(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    dist = tmp_path / "web" / "dist"
    assets = dist / "assets"
    assets.mkdir(parents=True)
    (assets / "bundle.js").write_text("/* test asset */", encoding="utf-8")
    (dist / "index.html").write_text(
        "<head><title>Veritas</title></head>", encoding="utf-8"
    )
    report = tmp_path / "examples" / "phase2.json"
    report.parent.mkdir()
    report.write_bytes(Path("examples/phase2.json").read_bytes())
    monkeypatch.chdir(tmp_path)


@pytest.fixture
def client(preview_layout: None) -> TestClient:
    return TestClient(preview.create_preview(PASSWORD, REVISION), base_url=ORIGIN)


def login(client: TestClient) -> str:
    session = client.post("/v1/session", json={"password": PASSWORD}, headers=HEADERS)
    assert session.status_code == 200
    assert "Secure" in session.headers["set-cookie"]
    assert "HttpOnly" in session.headers["set-cookie"]
    assert "SameSite=strict" in session.headers["set-cookie"]
    csrf = session.json()["csrf"]
    assert isinstance(csrf, str)
    return csrf


def test_preview_serves_the_shell_and_gates_report_reads(client: TestClient) -> None:
    shell = client.get("/").text
    assert f'<meta name="revision" content="{REVISION}">' in shell
    assert '<meta name="preview" content="readonly"></head>' in shell
    assert client.get("/assets/bundle.js").text == "/* test asset */"
    assert client.get("/examples/phase2.json").status_code == 404
    assert client.get("/v1/investigations").status_code == 401

    csrf = login(client)
    runs = client.get("/v1/investigations").json()["runs"]
    assert len(runs) == 1
    snapshot = runs[0]
    assert snapshot["status"] == "completed"
    assert snapshot["rule"] == "R7-v1"
    assert snapshot["version"] == 3
    assert snapshot["decisions"] == []
    assert snapshot["stale"] is False
    path = f"/v1/investigations/{snapshot['id']}"
    assert client.get(path).json() == snapshot

    evidence = client.get(path + "/artifacts/report").json()
    raw = json.loads(Path("examples/phase2.json").read_text(encoding="utf-8"))
    report_keys = set(raw) - {
        "id",
        "workspace",
        "restart",
        "resume",
        "anonymous_denied",
        "events",
    }
    assert evidence == snapshot["report"] == {key: raw[key] for key in report_keys}
    assert evidence["violations_cents"] == [5000]
    assert snapshot["report_sha256"] == digest(snapshot["id"], evidence)
    assert client.get(path + "/artifacts/unknown").status_code == 404
    assert (
        client.get(
            "/v1/investigations/00000000-0000-0000-0000-000000000000"
        ).status_code
        == 404
    )

    streamed = client.get(path + "/events", headers={"Last-Event-ID": "1"})
    assert streamed.headers["content-type"].startswith("text/event-stream")
    assert streamed.text == (
        'id: 2\nevent: progress\ndata: {"seq": 2, "status": "acquiring"}\n\n'
        'id: 3\nevent: progress\ndata: {"seq": 3, "status": "completed"}\n\n'
    )

    signed_out = client.delete("/v1/session", headers={**HEADERS, "X-CSRF-Token": csrf})
    assert signed_out.status_code == 204
    assert client.get(path + "/artifacts/report").status_code == 401


def test_preview_denies_foreign_requests(client: TestClient) -> None:
    assert client.get("http://127.0.0.1:18444/").status_code == 403
    assert client.get("/", headers={"Host": "localhost:18444"}).status_code == 403
    assert (
        client.get("/", headers={"Origin": "https://another-origin.test"}).status_code
        == 403
    )
    assert client.post("/v1/session", json={"password": PASSWORD}).status_code == 403
    assert (
        client.post(
            "/v1/session", json={"password": "wrong"}, headers=HEADERS
        ).status_code
        == 401
    )


def test_preview_excludes_execution_mutations_and_intake(
    monkeypatch: pytest.MonkeyPatch, preview_layout: None
) -> None:
    def with_intake(store: StoreProtocol, password: str, origin: str) -> FastAPI:
        app = create_app(store, password, origin)

        @app.get("/v1/repositories")
        def intake() -> dict[str, bool]:
            return {"private": True}

        return app

    monkeypatch.setattr(preview, "create_app", with_intake)
    client = TestClient(preview.create_preview(PASSWORD, REVISION), base_url=ORIGIN)
    csrf = login(client)
    run = client.get("/v1/investigations").json()["runs"][0]["id"]
    path = f"/v1/investigations/{run}"
    headers = {**HEADERS, "X-CSRF-Token": csrf, "Idempotency-Key": "demo-control"}
    assert (
        client.post(
            "/v1/investigations", headers=headers, json={"fixture": "shipping"}
        ).status_code
        == 405
    )
    assert client.post(path + "/cancel", headers=headers).status_code == 404
    assert (
        client.post(
            path + "/decisions",
            headers=headers,
            json={
                "finding": "shipping",
                "version": 3,
                "action": "acknowledge",
                "reason": "Example",
            },
        ).status_code
        == 404
    )
    assert client.get("/v1/repositories").status_code == 404
    assert client.post("/v1/hooks/github", headers=headers).status_code == 404
    assert client.get("/openapi.json").status_code == 404
    assert client.get(path).json()["version"] == 3


def test_preview_rejects_noncanonical_revisions() -> None:
    for invalid in ["", "staging", "a" * 39, "A" * 40, REVISION + "\n"]:
        with pytest.raises(ValueError, match="full Git SHA"):
            preview.create_preview(PASSWORD, invalid)


@pytest.mark.skipif(
    not Path(r"C:\Program Files\Git\usr\bin\openssl.exe").is_file(),
    reason="requires the Windows Git OpenSSL executable used by the local preview",
)
def test_preview_tls_files_are_temporary() -> None:
    with preview.preview_tls() as (cert, key):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert, key)
        assert (
            ssl.create_default_context(cafile=str(cert)).cert_store_stats()["x509_ca"]
            == 1
        )
    assert not cert.exists()
    assert not key.exists()


def test_preview_launch_keeps_password_private(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    observed: list[FastAPI] = []
    app = FastAPI()

    def prompt(message: str) -> str:
        assert "owner password" in message
        return PASSWORD

    def build(password: str, revision: str, site: Path) -> FastAPI:
        assert site == Path(".")
        assert password == PASSWORD
        assert revision == REVISION
        return app

    monkeypatch.setattr(getpass, "getpass", prompt)
    monkeypatch.setattr(preview, "create_preview", build)
    monkeypatch.setattr(preview, "serve_preview", observed.append)
    preview.main(["--revision", REVISION])

    assert observed == [app]
    output = capsys.readouterr()
    assert PASSWORD not in output.out + output.err


def test_preview_rejects_password_input_without_echo_control(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def unavailable(_: str) -> str:
        raise getpass.GetPassWarning

    monkeypatch.setattr(getpass, "getpass", unavailable)
    with pytest.raises(SystemExit, match="2"):
        preview.main(["--revision", REVISION])
    assert "Use an interactive terminal" in capsys.readouterr().err


@pytest.mark.skipif(
    not Path(r"C:\Program Files\Git\usr\bin\openssl.exe").is_file(),
    reason="requires local Git OpenSSL",
)
def test_preview_launch_uses_only_loopback_tls(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    app = FastAPI()
    routes: list[tuple[Path, Path]] = []

    def run(application: FastAPI, **settings: object) -> None:
        assert application is app
        assert settings["host"] == "127.0.0.1"
        assert settings["port"] == 18444
        assert settings["proxy_headers"] is False
        assert settings["access_log"] is False
        assert settings["ws"] == "none"
        assert settings["loop"] == "asyncio:SelectorEventLoop"
        cert = Path(str(settings["ssl_certfile"]))
        key = Path(str(settings["ssl_keyfile"]))
        assert cert.is_file()
        assert key.is_file()
        routes.append((cert, key))

    monkeypatch.setattr(uvicorn, "run", run)
    preview.serve_preview(app)
    assert len(routes) == 1
    assert all(not path.exists() for path in routes[0])
    assert re.search(r"Certificate SHA-256 [0-9a-f]{64}", capsys.readouterr().out)


def test_preview_gates_and_last_good(tmp_path: Path) -> None:
    from backend.preview_stage import active, publish, verify_run

    sha = "a" * 40
    jobs = [
        {"name": name, "conclusion": "success"}
        for name in ("verify", "windows", "database", "aggregate", "candidate")
    ]
    valid = {
        "headSha": sha,
        "event": "push",
        "headBranch": "staging",
        "conclusion": "success",
        "jobs": jobs,
        "workflowName": "Veritas checks",
    }
    verify_run(valid, sha)
    for change in (
        {"headSha": "b" * 40},
        {"headBranch": "main"},
        {"event": "pull_request"},
        {"jobs": jobs[:-1]},
        {"jobs": jobs + [{"name": "other", "conclusion": "failure"}]},
    ):
        with pytest.raises(ValueError):
            verify_run(valid | change, sha)
    site = tmp_path / "site"
    (site / "web/dist/assets").mkdir(parents=True)
    (site / "web/dist/index.html").write_text("<head></head>")
    asset = site / "web/dist/assets/index.js"
    asset.write_text("ok")
    (site / "examples").mkdir()
    (site / "examples/phase2.json").write_text("{}")
    publish(tmp_path, site, sha, lambda: None)

    def fail() -> None:
        raise RuntimeError("failed check")

    with pytest.raises(RuntimeError):
        publish(tmp_path, site, "b" * 40, fail)
    assert active(tmp_path) == (site, sha)
    asset.write_text("modified")
    with pytest.raises(ValueError):
        active(tmp_path)
