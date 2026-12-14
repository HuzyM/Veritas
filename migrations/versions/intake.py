"""Persist offline GitHub snapshots, delivery aliases and revocation."""

from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE github_repository (
            workspace uuid NOT NULL,
            repository bigint NOT NULL CHECK (repository > 0),
            installation bigint NOT NULL CHECK (installation > 0),
            active boolean NOT NULL DEFAULT true,
            PRIMARY KEY (workspace, repository),
            UNIQUE (workspace, repository, installation)
        )
    """)
    op.execute("""
        CREATE TABLE github_receipt (
            workspace uuid NOT NULL,
            repository bigint NOT NULL,
            installation bigint NOT NULL,
            id uuid NOT NULL,
            pr bigint NOT NULL CHECK (pr > 0),
            base text NOT NULL CHECK (base ~ '^[0-9a-f]{40}$' AND base <> repeat('0', 40)),
            head text NOT NULL CHECK (head ~ '^[0-9a-f]{40}$' AND head <> repeat('0', 40)),
            revision bigint NOT NULL CHECK (revision > 0),
            source text NOT NULL CHECK (source IN ('hook', 'manual', 'reconcile')),
            out_of_order boolean NOT NULL,
            received_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (workspace, repository, installation, id),
            UNIQUE (workspace, repository, installation, pr, revision),
            FOREIGN KEY (workspace, repository, installation)
                REFERENCES github_repository (workspace, repository, installation)
        )
    """)
    op.execute("""
        CREATE TABLE github_delivery (
            workspace uuid NOT NULL,
            repository bigint NOT NULL,
            installation bigint NOT NULL,
            delivery uuid NOT NULL,
            receipt uuid NOT NULL,
            digest bytea NOT NULL CHECK (octet_length(digest) = 32),
            PRIMARY KEY (workspace, repository, installation, delivery),
            FOREIGN KEY (workspace, repository, installation, receipt)
                REFERENCES github_receipt (workspace, repository, installation, id)
        )
    """)


def downgrade() -> None:
    op.drop_table("github_delivery")
    op.drop_table("github_receipt")
    op.drop_table("github_repository")
