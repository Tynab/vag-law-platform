from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class QueryRequest(BaseModel):
    question: str = Field(min_length=3, max_length=4000)
    document_ids: list[UUID] = Field(default_factory=list, max_length=50)
    top_k: int | None = Field(default=None, ge=1, le=20)
    as_of_date: date = Field(default_factory=date.today)
    require_effective: bool = True
    include_unknown_status: bool = True
    matter_reference: str | None = Field(default=None, max_length=255)


class QuerySource(BaseModel):
    document_id: UUID
    filename: str
    page_number: int
    label: str
    citation: str
    document_number: str | None = None
    article: str | None = None
    clause: str | None = None
    point: str | None = None
    legal_status: str = "unknown"
    # Ranking score (semantic similarity plus boosts for matching numbers/articles), capped at 1.
    score: float
    # Raw vector similarity, before the legal-reference boosts.
    semantic_score: float | None = None
    image_url: str | None = None


class QueryResponse(BaseModel):
    id: UUID
    answer: str
    key_points: list[str]
    legal_basis: list[str]
    sources: list[QuerySource]
    uncertainties: list[str]
    disclaimer: str
    as_of_date: date
    latency_ms: int


class QueryHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    question: str
    answer: str
    sources: list
    uncertainties: list
    key_points: list
    legal_basis: list
    disclaimer: str
    latency_ms: int
    created_at: datetime
