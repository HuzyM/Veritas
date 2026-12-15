"""Append-only decisions for the local reviewer."""

from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    op.execute("""CREATE TABLE review_decision (
      workspace uuid NOT NULL,id uuid NOT NULL,version bigint NOT NULL,
      actor text NOT NULL DEFAULT 'local owner',created timestamptz NOT NULL DEFAULT clock_timestamp(),
      action text NOT NULL CHECK(action IN ('acknowledge','dismiss')),
      reason text NOT NULL CHECK(length(trim(reason)) BETWEEN 1 AND 500),
      PRIMARY KEY(workspace,id,version),
      FOREIGN KEY(workspace,id) REFERENCES investigation(workspace,id)
    )""")
    op.execute(
        "CREATE INDEX recent_runs ON investigation(workspace,created DESC,id DESC)"
    )


def downgrade() -> None:
    op.drop_index("recent_runs", table_name="investigation")
    op.drop_table("review_decision")
