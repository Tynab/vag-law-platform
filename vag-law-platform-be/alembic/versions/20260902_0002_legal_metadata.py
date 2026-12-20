"""Add legal-document metadata and effective-date indexes."""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20260902_0002"
down_revision: str | None = "20260901_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("documents", sa.Column("title", sa.String(1000), nullable=True))
    op.add_column("documents", sa.Column("document_number", sa.String(255), nullable=True))
    op.add_column("documents", sa.Column("document_type", sa.String(120), nullable=True))
    op.add_column("documents", sa.Column("issuing_authority", sa.String(500), nullable=True))
    op.add_column("documents", sa.Column("issued_date", sa.Date(), nullable=True))
    op.add_column("documents", sa.Column("effective_date", sa.Date(), nullable=True))
    op.add_column("documents", sa.Column("expiry_date", sa.Date(), nullable=True))
    op.add_column(
        "documents",
        sa.Column("legal_status", sa.String(40), server_default="unknown", nullable=False),
    )
    op.add_column(
        "documents",
        sa.Column("legal_status_verified_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "documents",
        sa.Column("legal_status_verified_by_id", sa.UUID(), nullable=True),
    )
    op.create_foreign_key(
        "fk_documents_legal_status_verified_by",
        "documents",
        "users",
        ["legal_status_verified_by_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.add_column(
        "documents",
        sa.Column("jurisdiction", sa.String(120), server_default="Việt Nam", nullable=False),
    )
    op.add_column("documents", sa.Column("practice_area", sa.String(160), nullable=True))
    op.add_column("documents", sa.Column("matter_reference", sa.String(255), nullable=True))
    op.add_column(
        "documents",
        sa.Column("confidentiality", sa.String(40), server_default="internal", nullable=False),
    )
    op.add_column("documents", sa.Column("source_url", sa.String(2048), nullable=True))
    op.create_index("ix_documents_document_number", "documents", ["document_number"])
    op.create_index("ix_documents_document_type", "documents", ["document_type"])
    op.create_index("ix_documents_effective_date", "documents", ["effective_date"])
    op.create_index("ix_documents_expiry_date", "documents", ["expiry_date"])
    op.create_index("ix_documents_legal_status", "documents", ["legal_status"])
    op.create_index("ix_documents_practice_area", "documents", ["practice_area"])
    op.create_index("ix_documents_matter_reference", "documents", ["matter_reference"])
    op.create_index("ix_documents_confidentiality", "documents", ["confidentiality"])


def downgrade() -> None:
    op.drop_index("ix_documents_confidentiality", table_name="documents")
    op.drop_index("ix_documents_matter_reference", table_name="documents")
    op.drop_index("ix_documents_practice_area", table_name="documents")
    op.drop_index("ix_documents_legal_status", table_name="documents")
    op.drop_index("ix_documents_expiry_date", table_name="documents")
    op.drop_index("ix_documents_effective_date", table_name="documents")
    op.drop_index("ix_documents_document_type", table_name="documents")
    op.drop_index("ix_documents_document_number", table_name="documents")
    op.drop_constraint("fk_documents_legal_status_verified_by", "documents", type_="foreignkey")
    for column in (
        "source_url",
        "confidentiality",
        "matter_reference",
        "practice_area",
        "jurisdiction",
        "legal_status",
        "legal_status_verified_by_id",
        "legal_status_verified_at",
        "expiry_date",
        "effective_date",
        "issued_date",
        "issuing_authority",
        "document_type",
        "document_number",
        "title",
    ):
        op.drop_column("documents", column)
