import os
from concurrent.futures import ThreadPoolExecutor
from multiprocessing.synchronize import Event
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text

from backend.store import Store


def test_recovery() -> None:
    db = create_engine(os.environ["VERITAS_TEST_URL"])
    scope = uuid4()
    s = Store(db, scope)
    with ThreadPoolExecutor(4) as pool:
        ids = list(pool.map(lambda _: s.enqueue("one", "R7-v1"), range(8)))
    run = ids[0]
    assert len(set(ids)) == 1
    with pytest.raises(ValueError):
        s.enqueue("one", None)
    other = Store(db, uuid4())
    assert other.get(run) is None and other.cancel(run) is None
    assert other.events(run, 0) == []
    a = s.claim()
    assert a and s.claim() is None and s.renew(a)
    with db.begin() as c:
        c.execute(
            text(
                "update investigation set expires=now()-interval '1 second' where id=:id"
            ),
            {"id": run},
        )
    assert not s.finish(a, {"bad": True})
    b = Store(db, scope).claim()
    assert b and b.epoch > a.epoch
    assert not s.renew(a) and not s.finish(a, {})
    assert s.finish(b, {"ok": True})
    assert not s.finish(b, {})
    db.dispose()
    row = Store(db, scope).get(run)
    assert row and row["report"] == {"ok": True}
    assert s.cancel(run) == "completed"
    assert s.events(run, 2) == [
        {"seq": 3, "status": "acquiring"},
        {"seq": 4, "status": "completed"},
    ]
    second = s.enqueue("two", None)
    job = s.claim()
    assert job and s.cancel(second) == s.cancel(second) == "cancelled"
    assert not s.finish(job, {}) and not s.active(job)
    assert s.claim() is None


def test_locks_and_fences() -> None:
    from dataclasses import replace
    from threading import Barrier

    db = create_engine(
        os.environ["VERITAS_TEST_URL"],
        connect_args={"options": "-c statement_timeout=3000"},
    )
    s = Store(db, uuid4())
    first, second = [s.enqueue(str(i), None) for i in range(2)]
    with db.begin() as c:
        c.execute(
            text("select id from investigation where id=:id for update"), {"id": first}
        )
        job = s.claim()
        assert job and job.id == second
    barrier = Barrier(3)

    def compete(_: int) -> object:
        barrier.wait(timeout=5)
        return s.claim()

    with ThreadPoolExecutor(3) as pool:
        wins = [j for j in pool.map(compete, range(3)) if j]
    assert len(wins) == 1
    for bad in (replace(job, epoch=42), replace(job, version=42)):
        assert not s.active(bad) and not s.renew(bad) and not s.finish(bad, {})
    other = Store(db, uuid4())
    assert not other.active(job) and not other.renew(job) and not other.finish(job, {})
    gate = Barrier(2)

    def finish() -> bool:
        gate.wait(timeout=5)
        return s.finish(job, {"error": "timeout"})

    with ThreadPoolExecutor(1) as pool:
        future = pool.submit(finish)
        gate.wait(timeout=5)
        status = s.cancel(second)
        assert status == ("partial" if future.result() else "cancelled")
    assert s.events(second, 2) == [{"seq": 3, "status": status}]
    assert not s.finish(job, {})
    assert s.cancel(s.enqueue("queued", None)) == "cancelled"


def test_atomic_events() -> None:
    from unittest.mock import patch

    db = create_engine(os.environ["VERITAS_TEST_URL"])
    s = Store(db, uuid4())
    with (
        patch.object(s, "_event", side_effect=RuntimeError),
        pytest.raises(RuntimeError),
    ):
        s.enqueue("same", None)
    run = s.enqueue("same", "R7-v1")
    for action in (s.claim, lambda: s.cancel(run)):
        with (
            patch.object(s, "_event", side_effect=RuntimeError),
            pytest.raises(RuntimeError),
        ):
            action()
    j = s.claim()
    assert j and j.version == 2
    with (
        patch.object(s, "_event", side_effect=RuntimeError),
        pytest.raises(RuntimeError),
    ):
        s.finish(j, {})
    assert s.active(j)
    assert s.finish(j, {"error": "timeout"})
    assert s.events(run, 2) == [{"seq": 3, "status": "partial"}]


def test_corruption_denied() -> None:
    db = create_engine(os.environ["VERITAS_TEST_URL"])
    s = Store(db, uuid4())
    run = s.enqueue("sealed", None)
    job = s.claim()
    assert job and s.finish(job, {"valid": True})
    with db.begin() as c:
        c.execute(
            text("update investigation set report='{}' where id=:id"), {"id": run}
        )
    with pytest.raises(RuntimeError, match="integrity"):
        s.get(run)


def _pause_after_claim(url: str, workspace: str, claimed: Event) -> None:
    from threading import Event as Stop
    from unittest.mock import patch
    from uuid import UUID

    from backend.worker import once

    def blocked(*args: object) -> dict[str, object]:
        claimed.set()
        Stop().wait(30)
        return {"error": "worker was not interrupted"}

    with patch("backend.worker.run", side_effect=blocked):
        once(Store(create_engine(url), UUID(workspace)))


def test_process_loss_and_competing_reclaim() -> None:
    from multiprocessing import get_context
    from threading import Barrier

    from backend.store import Job

    url = os.environ["VERITAS_TEST_URL"]
    db = create_engine(url)
    scope = uuid4()
    store = Store(db, scope)
    run = store.enqueue("lost", None)
    # The real lease must be active even on hosts that deny fixture execution.
    context = get_context("spawn")
    claimed = context.Event()
    child = context.Process(target=_pause_after_claim, args=(url, str(scope), claimed))
    child.start()
    try:
        assert claimed.wait(15)
        assert child.is_alive() and store.active(Job(run, 1, 2, None))
    finally:
        child.kill()
        child.join(timeout=5)
    assert child.exitcode is not None and child.exitcode != 0
    assert store.claim() is None
    with db.begin() as c:
        c.execute(
            text("update investigation set expires=clock_timestamp() where id=:id"),
            {"id": run},
        )
    gate = Barrier(3)

    def race(_: int) -> Job | None:
        gate.wait(timeout=5)
        return Store(db, scope).claim()

    with ThreadPoolExecutor(3) as pool:
        winners = [j for j in pool.map(race, range(3)) if j]
    assert winners == [Job(run, 2, 3, None)]
    assert not store.finish(Job(run, 1, 2, None), {})
    assert store.finish(winners[0], {"error": "recovery test"})
    assert store.events(run, 3) == [{"seq": 4, "status": "partial"}]


def test_versioned_decisions() -> None:
    db = create_engine(os.environ["VERITAS_TEST_URL"])
    s = Store(db, uuid4())
    run = s.enqueue("first", "R7-v1")
    job = s.claim()
    assert job and s.finish(job, {"classification": "verified defect"})
    other = Store(db, uuid4())
    assert other.recent() == [] and other.decide(run, 3, "dismiss", "foreign") is None
    with ThreadPoolExecutor(2) as pool:
        outcomes = list(
            pool.map(lambda _: s.decide(run, 3, "dismiss", "<script>"), range(2))
        )
    assert sorted(str(x) for x in outcomes) == ["False", "True"]
    assert s.recent()[0]["decisions"] == [
        {"version": 4, "action": "dismiss", "reason": "<script>"}
    ]
    assert s.events(run, 3) == [{"seq": 4, "status": "completed"}]
    assert s.decide(run, 4, "acknowledge", "corrected")
    next_run = s.enqueue("next", "R7-v1")
    assert s.recent()[1]["stale"]
    assert not s.decide(run, 5, "dismiss", "stale")
    assert s.recent()[1]["report"] == {"classification": "verified defect"}
    job = s.claim()
    assert job and s.finish(job, {"error": "omitted"})
    assert not s.decide(next_run, 3, "dismiss", "partial")
    db.dispose()
