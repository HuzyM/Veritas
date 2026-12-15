import hashlib
import hmac
import json
import os
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from sqlalchemy import create_engine

from backend.github import (
    MAX_HOOK_BODY,
    Delivery,
    IntakeError,
    IntakeService,
    IntakeStore,
    Receipt,
    Revision,
    Source,
    simulated_intake,
)

SECRET = bytes(range(32))
DELIVERY = "12345678-0000-0000-0000-000000000001"
BASE = "1" * 40
HEAD = "2" * 40


def payload(
    *, revision: object = 1, base: object = BASE, head: object = HEAD, **changes: object
) -> bytes:
    return json.dumps(
        {
            "action": "opened",
            "installation": {"id": 1},
            "repository": {"id": 1},
            "number": 1,
            "pull_request": {"base": {"sha": base}, "head": {"sha": head}},
            "revision": revision,
            **changes,
        },
        separators=(",", ":"),
    ).encode("utf-8")


def signature(body: bytes) -> str:
    return "sha256=" + hmac.new(SECRET, body, hashlib.sha256).hexdigest()


def hook(
    service: IntakeService,
    body: bytes,
    delivery: str = DELIVERY,
    event: str = "pull_request",
) -> Receipt | None:
    return service.hook(body, signature=signature(body), delivery=delivery, event=event)


class RecordingStore:
    def __init__(self) -> None:
        self.calls: list[tuple[Revision, object, object]] = []

    def record(
        self, revision: Revision, source: Source, delivery: Delivery | None = None
    ) -> Receipt:
        self.calls.append((revision, source, delivery))
        return Receipt(
            id=DELIVERY,
            repository=revision.repository,
            installation=revision.installation,
            pr=revision.pr,
            base=revision.base,
            head=revision.head,
            revision=revision.revision,
            source=source,
            out_of_order=False,
        )

    def current(self, repository: int, installation: int, pr: int) -> Receipt | None:
        raise AssertionError("unexpected read")

    def receipt(
        self, repository: int, installation: int, receipt_id: UUID
    ) -> Receipt | None:
        raise AssertionError("unexpected read")

    def revoke(self, repository: int, installation: int) -> None:
        raise AssertionError("unexpected mutation")


def recording_service() -> tuple[IntakeService, RecordingStore]:
    store = RecordingStore()
    return IntakeService(store, SECRET), store


def test_signature_binds_the_exact_bytes() -> None:
    service, store = recording_service()
    body = payload()
    for change in ("sha1=" + "0" * 64, "sha256=" + "0" * 64, "sha256=é"):
        with pytest.raises(IntakeError, match="invalid_signature"):
            service.hook(
                body, signature=change, delivery=DELIVERY, event="pull_request"
            )
    with pytest.raises(IntakeError, match="invalid_signature"):
        service.hook(
            body + b" ",
            signature=signature(body),
            delivery=DELIVERY,
            event="pull_request",
        )
    assert store.calls == []
    receipt = hook(service, body)
    assert receipt and (receipt.base, receipt.head, receipt.revision) == (BASE, HEAD, 1)
    assert len(store.calls) == 1


@pytest.mark.parametrize(
    "body",
    [
        b" " * (MAX_HOOK_BODY + 1),
        b"[]",
        b"\xff",
        b'{"action":"opened","action":"opened"}',
        payload(revision=True),
        payload(revision=0),
        payload(revision="1"),
        payload(revision=2**63),
        payload(revision=float("nan")),
        payload(number=float("inf")),
        payload(base="A" * 40),
        payload(base="0" * 40),
        payload(base="a" * 39),
        payload(head="https://invalid.example/path"),
        payload(installation={"id": 1, "token": "placeholder"}),
        payload(repository={"id": 1, "url": "https://invalid.example/path"}),
        payload(extra=True),
        b'{"action":"opened","extra":' + b"[" * 20 + b"0" + b"]" * 20 + b"}",
    ],
)
def test_invalid_bodies_never_reach_storage(body: bytes) -> None:
    service, store = recording_service()
    with pytest.raises(IntakeError, match="invalid_input"):
        hook(service, body)
    assert not store.calls


@pytest.mark.parametrize(
    ("delivery", "event"),
    [("", "pull_request"), ("not-a-uuid", "pull_request"), (DELIVERY, "bad event")],
)
def test_header_grammar(delivery: str, event: str) -> None:
    service, store = recording_service()
    with pytest.raises(IntakeError, match="invalid_input"):
        hook(service, payload(), delivery, event)
    assert store.calls == []


def test_only_matching_repository_and_installation_can_pin() -> None:
    service, store = recording_service()
    for body in (payload(repository={"id": 2}), payload(installation={"id": 2})):
        with pytest.raises(IntakeError, match="inaccessible"):
            hook(service, body)
    assert not store.calls


def test_ignores_signed_event_and_action_without_storing() -> None:
    service, store = recording_service()
    assert hook(service, b"{}", event="ping") is None
    assert hook(service, b'{"action":"closed"}') is None
    assert store.calls == []


def test_intake_receipts_survive_new_service_and_preserve_pinned_revisions() -> None:
    db = create_engine(os.environ["VERITAS_TEST_URL"])
    workspace = uuid4()
    other_workspace = uuid4()
    try:
        service = simulated_intake(db, workspace, SECRET)
        original = service.manual(1, 1)
        assert (original.base, original.head, original.source) == (BASE, HEAD, "manual")
        assert service.reconcile(1, 1) == original
        assert hook(service, payload(), DELIVERY) == original
        advanced = hook(
            service,
            payload(revision=3, head="4" * 40, action="synchronize"),
            str(uuid4()),
        )
        old = hook(service, payload(revision=2, head="3" * 40), str(uuid4()))
        assert advanced and advanced.revision == 3 and not advanced.out_of_order
        assert old and old.revision == 2 and old.out_of_order
        db.dispose()
        restarted = simulated_intake(db, workspace, SECRET)
        assert restarted.current(1, 1) == advanced
        assert restarted.receipt(uuid4()) is None
        assert restarted.receipt(UUID(original.id)) == original
        assert hook(restarted, payload(), DELIVERY) == original
        assert restarted.reconcile(1, 1) == original
        with pytest.raises(IntakeError, match="conflict"):
            hook(restarted, payload() + b" ", DELIVERY)
        with pytest.raises(IntakeError, match="conflict"):
            hook(restarted, payload(head="6" * 40), str(uuid4()))
        isolated = simulated_intake(db, other_workspace, SECRET)
        assert isolated.receipt(UUID(original.id)) is None
        assert isolated.current(1, 1) is None
        separate = hook(isolated, payload(), DELIVERY)
        assert separate and separate.id != original.id
    finally:
        db.dispose()


def test_reconciliation_recovers_a_missed_delivery() -> None:
    db = create_engine(os.environ["VERITAS_TEST_URL"])
    try:
        workspace = uuid4()
        initial = simulated_intake(db, workspace, SECRET)
        first = initial.manual(1, 1)
        advanced = IntakeService(
            IntakeStore(db, workspace), SECRET, Revision(1, 1, 1, BASE, "3" * 40, 2)
        )
        recovered = advanced.reconcile(1, 1)
        assert recovered.id != first.id and recovered.source == "reconcile"
        assert recovered.head == "3" * 40
        assert advanced.current(1, 1) == recovered
        assert hook(advanced, payload(revision=2, head=recovered.head)) == recovered
        assert hook(advanced, payload(), str(uuid4())) == first
        assert advanced.current(1, 1) == recovered
    finally:
        db.dispose()


@pytest.mark.parametrize("_race", range(8))
def test_concurrent_delivery_and_revision_replay_are_atomic(_race: int) -> None:
    db = create_engine(os.environ["VERITAS_TEST_URL"])
    try:
        workspace = uuid4()
        payload_bytes = payload()
        gate = Barrier(4)

        def compete(_: int) -> Receipt | None:
            gate.wait(timeout=5)
            return hook(simulated_intake(db, workspace, SECRET), payload_bytes)

        with ThreadPoolExecutor(max_workers=4) as threads:
            results = list(threads.map(compete, range(8)))
        assert results[0] is not None and results == [results[0]] * 8
        service = simulated_intake(db, workspace, SECRET)
        assert hook(service, payload_bytes, str(uuid4())) == results[0]
        assert service.manual(1, 1) == results[0]
    finally:
        db.dispose()


def test_revocation_denies_new_and_replayed_access_after_restart() -> None:
    db = create_engine(os.environ["VERITAS_TEST_URL"])
    try:
        workspace = uuid4()
        service = simulated_intake(db, workspace, SECRET)
        receipt = hook(service, payload())
        assert receipt
        service.revoke(1)
        service.revoke(1)
        restarted = simulated_intake(db, workspace, SECRET)
        assert restarted.current(1, 1) is None
        assert restarted.receipt(UUID(receipt.id)) is None
        operations: tuple[Callable[[], Receipt | None], ...] = (
            lambda: hook(restarted, payload()),
            lambda: hook(restarted, payload(revision=2), str(uuid4())),
            lambda: restarted.manual(1, 1),
            lambda: restarted.reconcile(1, 1),
        )
        for operation in operations:
            with pytest.raises(IntakeError, match="inaccessible"):
                operation()
    finally:
        db.dispose()


def test_offline_intake_http() -> None:
    from fastapi.testclient import TestClient

    from backend.api import create_app
    from backend.store import Store

    origin = "https://127.0.0.1:18443"
    password = "local-only-synthetic-test"
    db = create_engine(os.environ["VERITAS_TEST_URL"])
    store = Store(db, uuid4())
    service = simulated_intake(db, store.w, SECRET)
    client = TestClient(
        create_app(store, password, origin, intake=service), base_url=origin
    )
    path = "/v1/hooks/github"
    raw = payload()
    signed = {
        "X-Hub-Signature-256": signature(raw),
        "X-GitHub-Delivery": DELIVERY,
        "X-GitHub-Event": "pull_request",
    }
    assert client.post(path, content=raw + b" ", headers=signed).status_code == 403
    receipt = client.post(path, content=raw, headers=signed)
    assert receipt.status_code == 202
    assert client.post(path, content=raw, headers=signed).json() == receipt.json()
    assert (
        client.post(
            path, content=raw, headers=signed | {"Origin": "https://evil.example"}
        ).status_code
        == 403
    )
    assert (
        client.post(
            path, content=raw, headers=signed | {"X-GitHub-Event": "ping"}
        ).status_code
        == 204
    )
    headers = {"Origin": origin}
    body = {"repository": 1, "pr": 1}
    manual = "/v1/intake/manual"
    assert client.post(manual, json=body, headers=headers).status_code == 401
    login = client.post("/v1/session", json={"password": password}, headers=headers)
    assert client.post(manual, json=body, headers=headers).status_code == 403
    headers["X-CSRF-Token"] = login.json()["csrf"]
    for url in (manual, "/v1/intake/reconcile"):
        assert client.post(url, json=body, headers=headers).json() == receipt.json()
        assert (
            client.post(
                url, json=body | {"url": "file:///tmp"}, headers=headers
            ).status_code
            == 422
        )
    assert store.recent() == []
    service.revoke(1)
    assert client.post(path, content=raw, headers=signed).status_code == 404
    assert client.post(manual, json=body, headers=headers).status_code == 404
    db.dispose()
