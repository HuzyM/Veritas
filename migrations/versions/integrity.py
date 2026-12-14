"""Bind reports to their run. Existing rows are local development data."""

import hashlib
import json

from alembic import op
from sqlalchemy import text

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    op.execute("ALTER TABLE investigation ADD COLUMN report_sha256 text")
    c = op.get_bind()
    for row in c.execute(
        text("SELECT id,report FROM investigation WHERE report IS NOT NULL")
    ):
        payload = json.dumps(
            [str(row.id), row.report],
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        c.execute(
            text("UPDATE investigation SET report_sha256=:digest WHERE id=:id"),
            {"id": row.id, "digest": hashlib.sha256(payload.encode()).hexdigest()},
        )
    op.execute(
        "ALTER TABLE investigation ADD CONSTRAINT report_pair CHECK ((report IS NULL)=(report_sha256 IS NULL))"
    )


def downgrade() -> None:
    op.drop_column("investigation", "report_sha256")
