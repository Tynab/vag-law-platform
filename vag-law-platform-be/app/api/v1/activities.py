from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.activity import Activity
from app.models.document import Document, DocumentStatus
from app.models.query import QueryHistory
from app.models.user import User
from app.schemas.activity import ActivityRead, DashboardStats

router = APIRouter(prefix="/activities", tags=["Activities"])


@router.get("", response_model=list[ActivityRead])
async def list_activities(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[Activity]:
    result = await db.scalars(
        select(Activity)
        .where(Activity.user_id == current_user.id)
        .order_by(Activity.created_at.desc())
        .limit(200)
    )
    return list(result)


@router.get("/stats", response_model=DashboardStats)
async def dashboard_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DashboardStats:
    def count_status(value: str):
        return func.count().filter(Document.status == value)

    documents = (
        await db.execute(
            select(
                func.count(),
                count_status(DocumentStatus.READY),
                count_status(DocumentStatus.PROCESSING),
                count_status(DocumentStatus.FAILED),
                func.coalesce(func.sum(Document.page_count), 0),
                func.coalesce(func.sum(Document.chunk_count), 0),
            ).where(Document.owner_id == current_user.id)
        )
    ).one()
    queries = await db.scalar(
        select(func.count())
        .select_from(QueryHistory)
        .where(QueryHistory.user_id == current_user.id)
    )
    total, ready, processing, failed, pages, chunks = documents
    return DashboardStats(
        total_documents=total,
        ready_documents=ready,
        processing_documents=processing,
        failed_documents=failed,
        total_pages=pages,
        total_chunks=chunks,
        total_queries=queries or 0,
    )
