"""Keep chunk text and ingestion state in PostgreSQL.

- document_chunks: chunk text, previously only stored in the vector metadata.
- documents.manual_metadata_fields: fields set by a person, never overwritten by extraction.
- query_history: keep the full answer (key points, legal basis, disclaimer).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261221_0004"
down_revision: str | None = "20261221_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "document_chunks",
        sa.Column("id", sa.String(255), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_document_chunks_document_id", "document_chunks", ["document_id"])
    op.add_column(
        "documents",
        sa.Column(
            "manual_metadata_fields",
            postgresql.JSONB(),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )
    for column in ("key_points", "legal_basis"):
        op.add_column(
            "query_history",
            sa.Column(
                column, postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False
            ),
        )
    op.add_column(
        "query_history",
        sa.Column("disclaimer", sa.Text(), server_default="", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("query_history", "disclaimer")
    op.drop_column("query_history", "legal_basis")
    op.drop_column("query_history", "key_points")
    op.drop_column("documents", "manual_metadata_fields")
    op.drop_index("ix_document_chunks_document_id", table_name="document_chunks")
    op.drop_table("document_chunks")
