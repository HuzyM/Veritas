"""Offline, read-only GitHub simulation and durable receipt interface."""

from typing import Protocol
from uuid import UUID

from sqlalchemy import Engine

from backend.github.model import (
    MAX_ID,
    Delivery,
    IntakeError,
    Receipt,
    Revision,
    Source,
)
from backend.github.parser import MAX_HOOK_BODY, decode_hook
from backend.github.store import IntakeStore

__all__ = [
    "MAX_HOOK_BODY",
    "Delivery",
    "IntakeError",
    "IntakeService",
    "IntakeStore",
    "Receipt",
    "Revision",
    "Source",
    "simulated_intake",
]

DEMO_REVISION = Revision(1, 1, 1, "1" * 40, "2" * 40, 1)


class ReceiptStore(Protocol):
    def record(
        self, revision: Revision, source: Source, delivery: Delivery | None = None
    ) -> Receipt: ...

    def current(
        self, repository: int, installation: int, pr: int
    ) -> Receipt | None: ...

    def receipt(
        self, repository: int, installation: int, receipt_id: UUID
    ) -> Receipt | None: ...

    def revoke(self, repository: int, installation: int) -> None: ...


class IntakeService:
    """The configured fixture defines the only accessible simulated repository."""

    def __init__(
        self,
        store: ReceiptStore,
        webhook_secret: bytes,
        fixture: Revision = DEMO_REVISION,
    ) -> None:
        if len(webhook_secret) < 32:
            raise ValueError("Configure an intake secret of at least 32 bytes.")
        self._store = store
        self._secret = webhook_secret
        self._fixture = fixture

    def hook(
        self, raw: bytes, *, signature: str, delivery: str, event: str
    ) -> Receipt | None:
        event_data = decode_hook(raw, self._secret, signature, delivery, event)
        if event_data is None:
            return None
        snapshot, delivery_identity = event_data
        if (
            snapshot.repository != self._fixture.repository
            or snapshot.installation != self._fixture.installation
        ):
            raise IntakeError("inaccessible")
        return self._store.record(snapshot, "hook", delivery_identity)

    def _fetch(self, repository: int, pr: int, source: Source) -> Receipt:
        if (
            type(repository) is not int
            or type(pr) is not int
            or not (0 < repository <= MAX_ID and 0 < pr <= MAX_ID)
        ):
            raise IntakeError("invalid_input")
        if repository != self._fixture.repository or pr != self._fixture.pr:
            raise IntakeError("inaccessible")
        return self._store.record(self._fixture, source)

    def manual(self, repository: int, pr: int) -> Receipt:
        return self._fetch(repository, pr, "manual")

    def reconcile(self, repository: int, pr: int) -> Receipt:
        return self._fetch(repository, pr, "reconcile")

    def current(self, repository: int, pr: int) -> Receipt | None:
        if repository != self._fixture.repository or not 0 < pr <= MAX_ID:
            return None
        return self._store.current(repository, self._fixture.installation, pr)

    def receipt(self, receipt_id: UUID) -> Receipt | None:
        return self._store.receipt(
            self._fixture.repository, self._fixture.installation, receipt_id
        )

    def revoke(self, repository: int) -> None:
        if repository != self._fixture.repository:
            raise IntakeError("inaccessible")
        self._store.revoke(repository, self._fixture.installation)


def simulated_intake(db: Engine, workspace: UUID, secret: bytes) -> IntakeService:
    return IntakeService(IntakeStore(db, workspace), secret)
