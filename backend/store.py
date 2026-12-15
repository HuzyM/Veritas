"""One transaction per transition. No connection survives a method call."""

import hashlib
import json
from dataclasses import dataclass
from uuid import UUID, uuid4

from sqlalchemy import Connection, Engine, text


@dataclass(frozen=True)
class Job:
    id: str
    epoch: int
    version: int
    rule: str | None


LIVE = """workspace=:w AND id=:id AND epoch=:epoch AND version=:version
AND status='acquiring' AND expires>clock_timestamp()"""


def digest(run: str, report: object) -> str:
    payload = json.dumps(
        [run, report], sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    return hashlib.sha256(payload.encode()).hexdigest()


class Store:
    def __init__(self, db: Engine, workspace: UUID):
        self.db = db
        self.w = workspace

    def _event(self, c: Connection, run: str) -> None:
        c.execute(
            text("""INSERT INTO run_event SELECT workspace,id,version,status FROM investigation
            WHERE workspace=:w AND id=:id"""),
            {"w": self.w, "id": run},
        )

    def enqueue(self, key: str, rule: str | None) -> str:
        p = {"w": self.w, "key": key, "rule": rule, "id": uuid4()}
        with self.db.begin() as c:
            self._serialize(c)
            new = c.scalar(
                text("""INSERT INTO investigation(workspace,id,request_key,policy,status)
                VALUES(:w,:id,:key,:rule,'queued') ON CONFLICT(workspace,request_key) DO NOTHING RETURNING id"""),
                p,
            )
            if new:
                self._event(c, str(new))
                return str(new)
            row = c.execute(
                text(
                    "SELECT id,policy FROM investigation WHERE workspace=:w AND request_key=:key"
                ),
                p,
            ).one()
            if row.policy != rule:
                raise ValueError("Conflicting key")
            return str(row.id)

    def _read(self, c: Connection, run: str | None = None) -> list[dict[str, object]]:
        rows = c.execute(
            text("""
        SELECT i.id::text,status,i.version,policy AS rule,report,report_sha256,
          EXISTS(SELECT 1 FROM investigation newer WHERE newer.workspace=i.workspace
             AND newer.policy IS NOT DISTINCT FROM i.policy
             AND (newer.created,newer.id)>(i.created,i.id)) AS stale,
          COALESCE((SELECT jsonb_agg(jsonb_build_object('action',d.action,
             'reason',d.reason,'version',d.version) ORDER BY d.version)
             FROM (SELECT action,reason,version FROM review_decision
                   WHERE workspace=i.workspace AND id=i.id ORDER BY version DESC LIMIT 30) d),
             '[]'::jsonb) AS decisions
        FROM investigation i WHERE workspace=:w AND (CAST(:id AS uuid) IS NULL OR i.id=:id)
        ORDER BY created DESC,i.id DESC LIMIT 30
        """),
            {"w": self.w, "id": run},
        ).mappings()
        result = []
        for row in rows:
            if (
                row["report"] is not None
                and digest(row["id"], row["report"]) != row["report_sha256"]
            ):
                raise RuntimeError("Report integrity failure")
            result.append(dict(row))
        return result

    def recent(self) -> list[dict[str, object]]:
        with self.db.connect() as c:
            return self._read(c)

    def get(self, run: str) -> dict[str, object] | None:
        with self.db.connect() as c:
            rows = self._read(c, run)
            return rows[0] if rows else None

    def decide(self, run: str, version: int, action: str, reason: str) -> bool | None:
        p = {
            "w": self.w,
            "id": run,
            "version": version,
            "action": action,
            "reason": reason,
        }
        with self.db.begin() as c:
            self._serialize(c)
            rows = self._read(c, run)
            if not rows:
                return None
            if rows[0]["stale"] or rows[0]["report"] is None:
                return False
            if not c.scalar(
                text("""UPDATE investigation SET version=version+1
                WHERE workspace=:w AND id=:id AND version=:version AND status='completed'
                RETURNING true"""),
                p,
            ):
                return False
            c.execute(
                text("""INSERT INTO review_decision(workspace,id,version,action,reason)
                VALUES(:w,:id,:version+1,:action,:reason)"""),
                p,
            )
            self._event(c, run)
            return True

    def _serialize(self, c: Connection) -> None:
        # A newer replay must not slip between the freshness check and decision.
        c.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(CAST(:w AS text),0))"),
            {"w": self.w},
        )

    def events(self, run: str, after: int) -> list[dict[str, object]]:
        with self.db.connect() as c:
            return [
                dict(r)
                for r in c.execute(
                    text("""SELECT seq,status FROM run_event
                WHERE workspace=:w AND id=:id AND seq>:after ORDER BY seq LIMIT 256"""),
                    {"w": self.w, "id": run, "after": after},
                ).mappings()
            ]

    def cancel(self, run: str) -> str | None:
        p = {"w": self.w, "id": run}
        with self.db.begin() as c:
            if c.scalar(
                text("""UPDATE investigation SET status='cancelled',version=version+1,expires=NULL
                WHERE workspace=:w AND id=:id AND status IN ('queued','acquiring') RETURNING id"""),
                p,
            ):
                self._event(c, run)
                return "cancelled"
            status = c.scalar(
                text("SELECT status FROM investigation WHERE workspace=:w AND id=:id"),
                p,
            )
            return str(status) if status else None

    def claim(self) -> Job | None:
        with self.db.begin() as c:
            row = c.execute(
                text("""UPDATE investigation SET status='acquiring',epoch=epoch+1,version=version+1,
              expires=clock_timestamp()+interval '60 seconds' WHERE workspace=:w AND id=(
              SELECT id FROM investigation WHERE workspace=:w AND (status='queued' OR
              (status='acquiring' AND expires<=clock_timestamp()))
              ORDER BY created,id LIMIT 1 FOR UPDATE SKIP LOCKED)
              RETURNING id,epoch,version,policy"""),
                {"w": self.w},
            ).first()
            if not row:
                return None
            self._event(c, str(row.id))
            return Job(str(row.id), row.epoch, row.version, row.policy)

    def active(self, job: Job) -> bool:
        with self.db.connect() as c:
            return bool(
                c.scalar(
                    text("SELECT true FROM investigation WHERE " + LIVE),
                    dict(w=self.w, **vars(job)),
                )
            )

    def renew(self, job: Job) -> bool:
        with self.db.begin() as c:
            return bool(
                c.scalar(
                    text(
                        "UPDATE investigation SET expires=clock_timestamp()+interval '60 seconds' WHERE "
                        + LIVE
                        + " RETURNING true"
                    ),
                    dict(w=self.w, **vars(job)),
                )
            )

    def finish(self, job: Job, report: dict[str, object]) -> bool:
        status = "partial" if "error" in report else "completed"
        with self.db.begin() as c:
            if not c.scalar(
                text(
                    """UPDATE investigation SET status=:status,expires=NULL,
                version=version+1,report=CAST(:report AS jsonb),report_sha256=:digest WHERE """
                    + LIVE
                    + " RETURNING true"
                ),
                dict(
                    w=self.w,
                    **vars(job),
                    report=json.dumps(report, allow_nan=False),
                    status=status,
                    digest=digest(job.id, report),
                ),
            ):
                return False
            self._event(c, job.id)
            return True
