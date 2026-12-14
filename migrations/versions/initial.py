from alembic import op

revision = "0001"
down_revision = None


def upgrade() -> None:
    op.execute("""
    CREATE TABLE investigation (
      workspace uuid NOT NULL, id uuid PRIMARY KEY, request_key text NOT NULL,
      policy text CHECK(policy IN ('R7-v1','R7-v2')),
      status text NOT NULL CHECK(status IN ('queued','acquiring','completed','partial','cancelled')),
      version bigint NOT NULL DEFAULT 1, epoch bigint NOT NULL DEFAULT 0,
      created timestamptz NOT NULL DEFAULT clock_timestamp(), expires timestamptz,
      report jsonb, UNIQUE(workspace,request_key), UNIQUE(workspace,id)
    )""")
    op.execute(
        "CREATE INDEX ready ON investigation(workspace,created) WHERE status='queued'"
    )
    op.execute(
        "CREATE INDEX reclaim ON investigation(workspace,expires) WHERE status='acquiring'"
    )
    op.execute("""CREATE TABLE run_event (
        workspace uuid NOT NULL,id uuid NOT NULL, seq bigint NOT NULL,status text NOT NULL,
        PRIMARY KEY(workspace,id,seq), FOREIGN KEY(workspace,id) REFERENCES investigation(workspace,id)
    )""")


def downgrade() -> None:
    op.drop_table("run_event")
    op.drop_table("investigation")
