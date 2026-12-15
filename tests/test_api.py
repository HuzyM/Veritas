import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend import api

ORIGIN = "https://localhost:8443"
RUN_ID = "25d18e7c-7a70-4885-b48e-83f049606a19"
MISSING_ID = "234d606a-7e65-45a3-9f98-93ba3fd31c0a"
PASSWORD = "demo-only-owner-password-longer-than-thirty-two"
COOKIE = "__Host-veritas_session"
SESSIONS = "/v1/session"
RUNS = "/v1/investigations"
RUN = f"{RUNS}/{RUN_ID}"


class FakeStore:
    def __init__(self) -> None:
        self.keys: dict[str, str | None] = {}
        self.rows: list[dict[str, object]] = [{"seq": 1, "status": "queued"}]
        self.report: dict[str, object] | None = None
        self.status = "queued"

    def enqueue(self, key: str, rule: str | None) -> str:
        if key in self.keys and self.keys[key] != rule:
            raise ValueError("private conflict detail")
        self.keys[key] = rule
        return RUN_ID

    def get(self, run: str) -> dict[str, object] | None:
        if run != RUN_ID or not self.keys:
            return None
        return {
            "id": run,
            "status": self.status,
            "version": self.rows[-1]["seq"],
            "report": self.report,
            "rule": next(iter(self.keys.values())),
        }

    def recent(self) -> list[dict[str, object]]:
        return [self.get(RUN_ID) or {}]

    def decide(self, run: str, version: int, action: str, reason: str) -> bool:
        if self.status != "completed" or version != self.rows[-1]["seq"]:
            return False
        self.rows.append({"seq": version + 1, "status": "completed"})
        return True

    def cancel(self, run: str) -> str | None:
        if self.get(run) is None:
            return None
        if self.status == "queued":
            self.status = "cancelled"
        return self.status

    def events(self, run: str, after: int) -> list[dict[str, object]]:
        assert run == RUN_ID
        return [row for row in self.rows if int(str(row["seq"])) > after]


@pytest.fixture
def store() -> FakeStore:
    return FakeStore()


@pytest.fixture
def client(store: FakeStore) -> TestClient:
    return TestClient(api.create_app(store, PASSWORD, ORIGIN), base_url=ORIGIN)


def login(client: TestClient) -> dict[str, str]:
    result = client.post(
        SESSIONS, headers={"Origin": ORIGIN}, json={"password": PASSWORD}
    )
    assert result.status_code == 200
    return {"Origin": ORIGIN, "X-CSRF-Token": result.json()["csrf"]}


def enqueue(client: TestClient, session_headers: dict[str, str]) -> None:
    result = client.post(
        RUNS,
        headers={**session_headers, "Idempotency-Key": "fixture-1"},
        json={"fixture": "shipping", "rule": "R7-v1"},
    )
    assert result.status_code == 202
    assert result.json() == {"id": RUN_ID}


def test_local_session_origin_rotation_expiry_and_revocation(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monotonic = [1.0]
    monkeypatch.setattr(api, "monotonic", lambda: monotonic[0])
    assert client.get(RUN).status_code == 401
    assert client.get(RUN, headers={"Host": "evil.example"}).status_code == 403
    assert client.post(SESSIONS, json={"password": PASSWORD}).status_code == 403
    invalid = client.post(
        SESSIONS, headers={"Origin": ORIGIN}, json={"password": "bad"}
    )
    assert invalid.status_code == 401
    assert "set-cookie" not in invalid.headers
    result = client.post(
        SESSIONS, headers={"Origin": ORIGIN}, json={"password": PASSWORD}
    )
    assert result.status_code == 200
    assert "no-store" in result.headers["cache-control"]
    set_cookie = result.headers["set-cookie"].lower()
    assert all(
        attribute in set_cookie
        for attribute in (
            COOKIE.lower(),
            "httponly",
            "secure",
            "samesite=strict",
            "path=/",
            "max-age=",
        )
    )
    old_cookie = client.cookies.get(COOKIE)
    old_token = result.json()["csrf"]
    session_headers = login(client)
    enqueue(client, session_headers)
    assert session_headers["X-CSRF-Token"] != old_token
    assert client.cookies.get(COOKIE) != old_cookie
    assert (
        client.get(RUN, headers={"Cookie": f"{COOKIE}={old_cookie}"}).status_code == 401
    )
    assert (
        client.get(RUN, headers={"Origin": "https://evil.example"}).status_code == 403
    )
    assert client.get(RUN).status_code == 200
    assert client.delete(SESSIONS, headers={"Origin": ORIGIN}).status_code == 403
    assert client.delete(SESSIONS, headers=session_headers).status_code == 204
    assert client.get(RUN).status_code == 401
    login(client)
    monotonic[0] = 10**6
    assert client.get(RUN).status_code == 401


def test_create_validation_and_idempotency(
    client: TestClient, store: FakeStore
) -> None:
    session_headers = login(client)
    headers = {**session_headers, "Idempotency-Key": "fixture-1"}
    enqueue(client, session_headers)
    enqueue(client, session_headers)
    result = client.post(
        RUNS, headers=headers, json={"fixture": "shipping", "rule": "R7-v2"}
    )
    assert result.status_code == 409
    assert set(result.json()) == {"code", "message", "request_id", "retryable"}
    assert "private conflict detail" not in result.text
    for data in (
        {"fixture": "other", "rule": None},
        {"fixture": "shipping", "rule": "forged"},
        {"fixture": "shipping", "rule": None, "workspace": "other-tenant"},
    ):
        invalid = client.post(RUNS, headers=headers, json=data)
        assert invalid.status_code == 422
        assert "other-tenant" not in invalid.text
    wrong_token = {**headers, "X-CSRF-Token": "invalid"}
    assert (
        client.post(RUNS, headers=wrong_token, json={"fixture": "shipping"}).status_code
        == 403
    )
    assert (
        client.post(
            RUNS, headers=session_headers, json={"fixture": "shipping"}
        ).status_code
        == 422
    )
    duplicate_key = list(headers.items()) + [("Idempotency-Key", "fixture-2")]
    assert (
        client.post(
            RUNS, headers=duplicate_key, json={"fixture": "shipping"}
        ).status_code
        == 422
    )
    duplicate_json = '{"fixture":"other","fixture":"shipping"}'
    assert (
        client.post(
            RUNS,
            headers={**headers, "Content-Type": "application/json"},
            content=duplicate_json,
        ).status_code
        == 422
    )
    body = (part for part in (b'{"fixture":', b" " * 20_000, b'"shipping"}'))
    assert (
        client.post(
            RUNS, headers={**headers, "Content-Type": "application/json"}, content=body
        ).status_code
        == 413
    )
    assert store.keys == {"fixture-1": "R7-v1"}


def test_snapshot_events_report_and_cancel(
    client: TestClient, store: FakeStore
) -> None:
    session_headers = login(client)
    enqueue(client, session_headers)
    store.rows.append({"seq": 2, "status": "baseline"})
    assert client.get(RUN).json()["version"] == 2
    reply = client.get(f"{RUN}/events", headers={"Last-Event-ID": "1"})
    assert reply.status_code == 200
    assert reply.headers["content-type"].startswith("text/event-stream")
    assert reply.text.startswith("id: 2\nevent: progress\n")
    assert "id: 1\n" not in reply.text
    for cursor in ("999", "0"):
        store.rows[:] = [{"seq": 2, "status": "baseline"}]
        reply = client.get(f"{RUN}/events", headers={"Last-Event-ID": cursor})
        assert reply.text.startswith("id: 2\nevent: snapshot\n")
        assert json.loads(reply.text.split("data: ", 1)[1])["id"] == RUN_ID
    assert (
        client.get(f"{RUN}/events", headers={"Last-Event-ID": "-1"}).status_code == 422
    )
    assert client.get(f"{RUN}/artifacts/report").status_code == 404
    store.report = {"classification": "verified"}
    assert client.get(f"{RUN}/artifacts/report").json() == store.report
    assert client.get(f"{RUN}/artifacts/other").status_code == 404
    assert client.get(f"{RUNS}/{MISSING_ID}/artifacts/report").status_code == 404
    assert client.post(f"{RUN}/cancel", headers={"Origin": ORIGIN}).status_code == 403
    for _ in range(2):
        result = client.post(f"{RUN}/cancel", headers=session_headers)
        assert result.status_code == 202
        assert result.json() == {"status": "cancelled"}
    assert client.delete(SESSIONS, headers=session_headers).status_code == 204
    for path in (RUN, f"{RUN}/events", f"{RUN}/artifacts/report"):
        assert client.get(path).status_code == 401


def test_store_failure_uses_safe_retryable_error(
    client: TestClient, store: FakeStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unavailable(_: str) -> None:
        raise RuntimeError("do-not-expose-connection-string")

    login(client)
    monkeypatch.setattr(store, "get", unavailable)
    response = client.get(RUN)
    assert response.status_code == 503
    assert response.json()["retryable"] is True
    assert "do-not-expose" not in response.text


def test_empty_actions_and_restart(client: TestClient, store: FakeStore) -> None:
    session_headers = login(client)
    enqueue(client, session_headers)
    assert (
        client.post(f"{RUN}/cancel", headers=session_headers, json={}).status_code
        == 422
    )
    assert (
        client.request("DELETE", SESSIONS, headers=session_headers, json={}).status_code
        == 422
    )
    assert client.get(RUN).json()["status"] == "queued"
    restarted = TestClient(api.create_app(store, PASSWORD, ORIGIN), base_url=ORIGIN)
    old_cookie = client.cookies.get(COOKIE)
    assert (
        restarted.get(RUN, headers={"Cookie": f"{COOKIE}={old_cookie}"}).status_code
        == 401
    )
    assert restarted.get(f"{RUN}/artifacts/other").status_code == 401
    login(restarted)
    assert restarted.get(RUN).json()["status"] == "queued"


def test_login_rejects_invalid_unicode_without_echo(client: TestClient) -> None:
    response = client.post(
        SESSIONS,
        headers={"Origin": ORIGIN, "Content-Type": "application/json"},
        content=rb'{"password":"\ud800"}',
    )
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_input"


@pytest.mark.parametrize(
    "origin", ["http://localhost:8443", "https://example.org", "https://localhost/path"]
)
def test_requires_https_loopback_configuration(store: FakeStore, origin: str) -> None:
    with pytest.raises(ValueError, match="HTTPS loopback"):
        api.create_app(store, PASSWORD, origin)


def test_requires_configured_owner_password(store: FakeStore) -> None:
    with pytest.raises(ValueError, match="20 to 512"):
        api.create_app(store, "short-password", ORIGIN)


def test_decisions(client: TestClient, store: FakeStore) -> None:
    assert client.get(RUNS).status_code == 401
    headers = login(client)
    enqueue(client, headers)
    assert client.get(RUNS).json()["runs"][0]["id"] == RUN_ID
    path = RUN + "/decisions"
    body = {
        "version": 1,
        "action": "dismiss",
        "reason": "<b>example</b>",
        "finding": "shipping",
    }
    assert client.post(path, headers={"Origin": ORIGIN}, json=body).status_code == 403
    for fields in (
        {"version": True},
        {"reason": "  "},
        {"reason": "a" * 501},
        {"finding": "other"},
        {"reason": "a\0"},
    ):
        assert client.post(path, headers=headers, json=body | fields).status_code == 422
    assert client.post(path, headers=headers, json=body).status_code == 409
    store.status = "completed"
    assert client.post(path, headers=headers, json=body).status_code == 201
    assert client.post(path, headers=headers, json=body).status_code == 409


def test_web_surface(store: FakeStore, tmp_path: Path) -> None:
    from backend.web import mount_client

    app = api.create_app(store, PASSWORD, ORIGIN)
    (tmp_path / "index.html").write_text("<head></head>")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "index-aaa.js").write_text("ok")
    (tmp_path / "assets" / "secret.txt").write_text("private")
    mount_client(app, tmp_path)
    client = TestClient(app, base_url=ORIGIN)
    assert "script-src 'self'" in client.get("/").headers["content-security-policy"]
    assert client.get("/assets/index-aaa.js").text == "ok"
    assert client.get("/assets/secret.txt").status_code == 404
    assert client.get("/", headers={"Host": "evil.example"}).status_code == 403


def test_reject_linked_shell(store: FakeStore, tmp_path: Path) -> None:
    from backend.web import mount_client

    app = api.create_app(store, PASSWORD, ORIGIN)
    root = tmp_path / "dist"
    (root / "assets").mkdir(parents=True)
    outside = tmp_path / "other.html"
    outside.write_text("outside")
    (root / "index.html").hardlink_to(outside)
    with pytest.raises(ValueError, match="build"):
        mount_client(app, root)


def test_reject_linked_directory(store: FakeStore, tmp_path: Path) -> None:
    from backend.web import mount_client

    root = tmp_path / "dist"
    root.mkdir()
    (root / "index.html").write_text("<head></head>")
    outside = tmp_path / "other"
    outside.mkdir()
    try:
        (root / "assets").symlink_to(outside, target_is_directory=True)
    except OSError:
        # Windows may not grant symlink creation. Exercise the reparse check
        # without changing developer mode or system privileges.
        from unittest.mock import patch

        (root / "assets").mkdir()
        with (
            patch.object(Path, "is_junction", lambda path: path == root / "assets"),
            pytest.raises(ValueError, match="build"),
        ):
            mount_client(api.create_app(store, PASSWORD, ORIGIN), root)
        return
    with pytest.raises(ValueError, match="build"):
        mount_client(api.create_app(store, PASSWORD, ORIGIN), root)
