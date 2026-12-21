from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    filename: str
    content_type: str
    size_bytes: int
    status: str
    page_count: int
    chunk_count: int
    error_message: str | None
    title: str | None
    document_number: str | None
    document_type: str | None
    issuing_authority: str | None
    issued_date: date | None
    effective_date: date | None
    expiry_date: date | None
    legal_status: str
    legal_status_verified_at: datetime | None
    legal_status_verified_by_id: UUID | None
    jurisdiction: str
    practice_area: str | None
    matter_reference: str | None
    confidentiality: str
    source_url: str | None
    created_at: datetime
    updated_at: datetime
    # Pending with no progress for VAG_STALE_AFTER_MINUTES: may be reprocessed or deleted.
    stale: bool = False


class DocumentDownload(BaseModel):
    url: str
    expires_in: int


class DocumentMetadataUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=1000)
    document_number: str | None = Field(default=None, max_length=255)
    document_type: str | None = Field(default=None, max_length=120)
    issuing_authority: str | None = Field(default=None, max_length=500)
    issued_date: date | None = None
    effective_date: date | None = None
    expiry_date: date | None = None
    legal_status: str | None = Field(default=None, max_length=40)
    jurisdiction: str | None = Field(default=None, max_length=120)
    practice_area: str | None = Field(default=None, max_length=160)
    matter_reference: str | None = Field(default=None, max_length=255)
    confidentiality: str | None = Field(default=None, max_length=40)
    source_url: HttpUrl | None = None
