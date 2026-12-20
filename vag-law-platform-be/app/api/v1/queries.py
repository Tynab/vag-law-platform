from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.query import QueryHistory
from app.models.user import User
from app.schemas.query import QueryHistoryRead, QueryRequest, QueryResponse
from app.services.vag import answer_query

router = APIRouter(prefix="/queries", tags=["VAG Queries"])


@router.post("", response_model=QueryResponse)
async def query_knowledge(
    payload: QueryRequest,
    current_user: User = Depends(get_current_user),
) -> QueryResponse:
    try:
        return await answer_query(user_id=current_user.id, request=payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/history", response_model=list[QueryHistoryRead])
async def query_history(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[QueryHistory]:
    result = await db.scalars(
        select(QueryHistory)
        .where(QueryHistory.user_id == current_user.id)
        .order_by(QueryHistory.created_at.desc())
        .limit(100)
    )
    return list(result)
