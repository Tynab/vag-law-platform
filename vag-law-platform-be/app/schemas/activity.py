from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ActivityRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    action: str
    resource_type: str
    resource_id: str | None
    details: dict
    created_at: datetime


class DashboardStats(BaseModel):
    total_documents: int
    ready_documents: int
    processing_documents: int
    failed_documents: int
    total_pages: int
    total_chunks: int
    total_queries: int
