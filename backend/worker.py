"""Claim a single replay at a time and fence all durable effects."""

import os
import time
from uuid import UUID

from sqlalchemy import create_engine

from backend.runner import run
from backend.store import Store


def once(store: Store) -> bool:
    job = store.claim()
    if job is None:
        return False
    renew_at = time.monotonic() + 15
    poll_at = 0.0

    def cancelled() -> bool:
        nonlocal renew_at, poll_at
        now = time.monotonic()
        if now >= renew_at:
            renew_at = now + 15
            return not store.renew(job)
        if now >= poll_at:
            poll_at = now + 0.2
            return not store.active(job)
        return False

    report = run(job.rule, cancelled)
    store.finish(job, report)
    return True


def configured_store() -> Store:
    return Store(
        create_engine(
            os.environ.pop("VERITAS_DATABASE_URL"),
            hide_parameters=True,
            pool_pre_ping=True,
            connect_args={"connect_timeout": 3, "options": "-c statement_timeout=3000"},
        ),
        UUID(os.environ["VERITAS_WORKSPACE"]),
    )


def supervise(queue: Store) -> None:
    from sqlalchemy.exc import OperationalError

    delay = 1
    while True:
        try:
            if not once(queue):
                time.sleep(0.5)
            delay = 1
        except OperationalError:
            time.sleep(delay)
            delay = min(15, delay * 2)


if __name__ == "__main__":
    supervise(configured_store())
