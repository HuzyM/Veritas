"""Scope receipt operations and serialize each repository's intake with revocation."""

from uuid import UUID, uuid4

from sqlalchemy import Connection, Engine, RowMapping, text

from backend.github.model import Delivery, IntakeError, Receipt, Revision, Source

COLUMNS = "r.id, r.repository, r.installation, r.pr, r.base, r.head, r.revision, r.source, r.out_of_order"
RECEIPTS = f"SELECT {COLUMNS} FROM github_receipt AS r"
SCOPE = "r.workspace=:workspace AND r.repository=:repository AND r.installation=:installation"
ACTIVE_REPOSITORY = """
    JOIN github_repository AS repo
      ON (repo.workspace, repo.repository, repo.installation) =
         (r.workspace, r.repository, r.installation)
"""


def _receipt(row: RowMapping) -> Receipt:
    return Receipt(
        id=str(row.id),
        repository=row.repository,
        installation=row.installation,
        pr=row.pr,
        base=row.base,
        head=row.head,
        revision=row.revision,
        source=row.source,
        out_of_order=row.out_of_order,
    )


class IntakeStore:
    def __init__(self, db: Engine, workspace: UUID):
        self._db = db
        self._workspace = workspace

    def _scope(self, repository: int, installation: int) -> dict[str, UUID | int]:
        return {
            "workspace": self._workspace,
            "repository": repository,
            "installation": installation,
        }

    def _lock_repository(self, conn: Connection, scope: dict[str, UUID | int]) -> bool:
        conn.execute(
            text("""
                INSERT INTO github_repository (workspace, repository, installation)
                VALUES (:workspace, :repository, :installation)
                ON CONFLICT (workspace, repository) DO NOTHING
            """),
            scope,
        )
        active: bool | None = conn.scalar(
            text("""
                SELECT active FROM github_repository
                WHERE workspace=:workspace AND repository=:repository
                  AND installation=:installation
                FOR UPDATE
            """),
            scope,
        )
        if active is None:
            raise IntakeError("inaccessible")
        return active

    def record(
        self, revision: Revision, source: Source, delivery: Delivery | None = None
    ) -> Receipt:
        scope = self._scope(revision.repository, revision.installation)
        target = {**scope, "pr": revision.pr, "revision": revision.revision}
        with self._db.begin() as conn:
            if not self._lock_repository(conn, scope):
                raise IntakeError("inaccessible")
            if delivery is not None:
                replay = (
                    conn.execute(
                        text(
                            f"""SELECT {COLUMNS}, d.digest
                            FROM github_receipt AS r
                            JOIN github_delivery AS d
                              ON (d.workspace, d.repository, d.installation, d.receipt) =
                                 (r.workspace, r.repository, r.installation, r.id)
                            WHERE """
                            + SCOPE
                            + " AND d.delivery=:delivery"
                        ),
                        {**scope, "delivery": delivery.id},
                    )
                    .mappings()
                    .one_or_none()
                )
                if replay is not None:
                    if replay.digest != delivery.digest:
                        raise IntakeError("conflict")
                    return _receipt(replay)
            row = (
                conn.execute(
                    text(
                        RECEIPTS
                        + " WHERE "
                        + SCOPE
                        + " AND r.pr=:pr AND r.revision=:revision"
                    ),
                    target,
                )
                .mappings()
                .one_or_none()
            )
            if row is None:
                row = (
                    conn.execute(
                        text("""
                        INSERT INTO github_receipt
                            (workspace, repository, installation, id, pr, base, head,
                             revision, source, out_of_order)
                        SELECT :workspace, :repository, :installation, :id,
                               :pr, :base, :head, :revision, :source,
                               EXISTS (
                                   SELECT 1 FROM github_receipt AS r
                                   WHERE r.workspace=:workspace AND r.repository=:repository
                                     AND r.installation=:installation AND r.pr=:pr
                                     AND r.revision>:revision
                               )
                        RETURNING id, repository, installation, pr, base, head,
                                  revision, source, out_of_order
                    """),
                        {
                            **target,
                            "id": uuid4(),
                            "base": revision.base,
                            "head": revision.head,
                            "source": source,
                        },
                    )
                    .mappings()
                    .one()
                )
            if row.base != revision.base or row.head != revision.head:
                raise IntakeError("conflict")
            if delivery is not None:
                conn.execute(
                    text("""
                        INSERT INTO github_delivery
                            (workspace, repository, installation, delivery, receipt, digest)
                        VALUES
                            (:workspace, :repository, :installation, :delivery, :receipt, :digest)
                    """),
                    {
                        **scope,
                        "delivery": delivery.id,
                        "receipt": row.id,
                        "digest": delivery.digest,
                    },
                )
            return _receipt(row)

    def current(self, repository: int, installation: int, pr: int) -> Receipt | None:
        with self._db.connect() as conn:
            row = (
                conn.execute(
                    text(
                        RECEIPTS
                        + ACTIVE_REPOSITORY
                        + " WHERE "
                        + SCOPE
                        + " AND repo.active AND r.pr=:pr ORDER BY r.revision DESC LIMIT 1"
                    ),
                    {**self._scope(repository, installation), "pr": pr},
                )
                .mappings()
                .one_or_none()
            )
            return _receipt(row) if row is not None else None

    def receipt(
        self, repository: int, installation: int, receipt_id: UUID
    ) -> Receipt | None:
        with self._db.connect() as conn:
            row = (
                conn.execute(
                    text(
                        RECEIPTS
                        + ACTIVE_REPOSITORY
                        + " WHERE "
                        + SCOPE
                        + " AND repo.active AND r.id=:id"
                    ),
                    {**self._scope(repository, installation), "id": receipt_id},
                )
                .mappings()
                .one_or_none()
            )
            return _receipt(row) if row is not None else None

    def revoke(self, repository: int, installation: int) -> None:
        scope = self._scope(repository, installation)
        with self._db.begin() as conn:
            if self._lock_repository(conn, scope):
                conn.execute(
                    text("""
                        UPDATE github_repository SET active=false
                        WHERE workspace=:workspace AND repository=:repository
                          AND installation=:installation
                    """),
                    scope,
                )
