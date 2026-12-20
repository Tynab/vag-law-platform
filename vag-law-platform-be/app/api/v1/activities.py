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
    total_documents = await db.scalar(
        select(func.count()).select_from(Document).where(Document.owner_id == current_user.id)
    )
    ready = await db.scalar(
        select(func.count())
        .select_from(Document)
        .where(
            Document.owner_id == current_user.id,
            Document.status == DocumentStatus.READY,
        )
    )
    pages = await db.scalar(
        select(func.coalesce(func.sum(Document.page_count), 0)).where(
            Document.owner_id == current_user.id
        )
    )
    chunks = await db.scalar(
        select(func.coalesce(func.sum(Document.chunk_count), 0)).where(
            Document.owner_id == current_user.id
        )
    )
    processing = await db.scalar(
        select(func.count())
        .select_from(Document)
        .where(
            Document.owner_id == current_user.id,
            Document.status == DocumentStatus.PROCESSING,
        )
    )
    failed = await db.scalar(
        select(func.count())
        .select_from(Document)
        .where(
            Document.owner_id == current_user.id,
            Document.status == DocumentStatus.FAILED,
        )
    )
    queries = await db.scalar(
        select(func.count())
        .select_from(QueryHistory)
        .where(QueryHistory.user_id == current_user.id)
    )
    return DashboardStats(
        total_documents=total_documents or 0,
        ready_documents=ready or 0,
        processing_documents=processing or 0,
        failed_documents=failed or 0,
        total_pages=pages or 0,
        total_chunks=chunks or 0,
        total_queries=queries or 0,
    )
