import uuid
from datetime import date, datetime

from sqlalchemy import BigInteger, Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin


class DocumentStatus:
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class LegalStatus:
    UNKNOWN = "unknown"
    DRAFT = "draft"
    EFFECTIVE = "effective"
    PARTIALLY_EFFECTIVE = "partially_effective"
    EXPIRED = "expired"
    REPEALED = "repealed"


class Confidentiality:
    PUBLIC = "public"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    PRIVILEGED = "privileged"


class Document(TimestampMixin, Base):
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    filename: Mapped[str] = mapped_column(String(512))
    content_type: Mapped[str] = mapped_column(String(128))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    checksum_sha256: Mapped[str] = mapped_column(String(64), index=True)
    s3_key: Mapped[str] = mapped_column(String(1024), unique=True)
    status: Mapped[str] = mapped_column(String(32), default=DocumentStatus.UPLOADED, index=True)
    page_count: Mapped[int] = mapped_column(Integer, default=0)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    title: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    document_number: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    document_type: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    issuing_authority: Mapped[str | None] = mapped_column(String(500), nullable=True)
    issued_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    legal_status: Mapped[str] = mapped_column(
        String(40), default=LegalStatus.UNKNOWN, server_default=LegalStatus.UNKNOWN, index=True
    )
    legal_status_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    legal_status_verified_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    jurisdiction: Mapped[str] = mapped_column(
        String(120), default="Việt Nam", server_default="Việt Nam"
    )
    practice_area: Mapped[str | None] = mapped_column(String(160), nullable=True, index=True)
    matter_reference: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    confidentiality: Mapped[str] = mapped_column(
        String(40),
        default=Confidentiality.INTERNAL,
        server_default=Confidentiality.INTERNAL,
        index=True,
    )
    source_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)

    owner = relationship("User", back_populates="documents", foreign_keys=[owner_id])
