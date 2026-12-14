import os
from uuid import uuid4

from sqlalchemy import create_engine

from backend.store import Store
from backend.worker import once


def test_worker() -> None:
    s = Store(create_engine(os.environ["VERITAS_TEST_URL"]), uuid4())
    assert not once(s)
    run = s.enqueue("one", "R7-v1")
    assert once(s)
    row = s.get(run)
    assert row and row["status"] == "completed"
    report = row["report"]
    assert isinstance(report, dict) and report["classification"] == "verified defect"


def test_api_restart() -> None:
    import secrets

    from fastapi.testclient import TestClient

    from backend.api import create_app

    db = create_engine(os.environ["VERITAS_TEST_URL"])
    scope = uuid4()
    origin = "https://127.0.0.1:8443"
    password = secrets.token_hex(32)

    def login() -> TestClient:
        client = TestClient(
            create_app(Store(db, scope), password, origin), base_url=origin
        )
        client.headers.update({"origin": origin})
        client.headers["x-csrf-token"] = client.post(
            "/v1/session", json={"password": password}
        ).json()["csrf"]
        return client

    client = login()
    body = {"fixture": "shipping", "rule": "R7-v2"}
    posted = client.post(
        "/v1/investigations", json=body, headers={"Idempotency-Key": "intentional"}
    )
    path = "/v1/investigations/" + posted.json()["id"]
    assert client.get(path).json()["status"] == "queued"
    assert once(Store(db, scope))
    db.dispose()
    fresh = login()
    events = fresh.get(path + "/events", headers={"Last-Event-ID": "1"})
    assert (
        "id: 2" in events.text
        and "id: 1" not in events.text
        and "completed" in events.text
    )
    assert fresh.get(path + "/artifacts/report").json()["classification"] == "refuted"
    fresh.cookies.clear()
    for suffix in ("", "/events", "/artifacts/report"):
        assert fresh.get(path + suffix).status_code == 401


def test_transient_outage() -> None:
    from unittest.mock import Mock, patch

    from sqlalchemy.exc import OperationalError

    from backend.worker import supervise

    with (
        patch(
            "backend.worker.once",
            side_effect=[
                OperationalError(None, None, Exception()),
                True,
                KeyboardInterrupt,
            ],
        ) as work,
        patch("backend.worker.time.sleep") as delay,
    ):
        try:
            supervise(Mock())
        except KeyboardInterrupt:
            pass
        assert work.call_count == 3
        delay.assert_called_once_with(1)
