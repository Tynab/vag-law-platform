import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.upstream import UPSTREAM_ERRORS
from app.models.query import QueryHistory
from app.models.user import User
from app.schemas.query import QueryHistoryRead, QueryRequest, QueryResponse
from app.services.vag import ModelOutputError, NoEvidenceError, answer_query

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/queries", tags=["VAG Queries"])


@router.post("", response_model=QueryResponse)
async def query_knowledge(
    payload: QueryRequest,
    current_user: User = Depends(get_current_user),
) -> QueryResponse:
    try:
        return await answer_query(user_id=current_user.id, request=payload)
    except NoEvidenceError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ModelOutputError as exc:
        logger.warning("Unusable model answer: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Mô hình AI không trả về câu trả lời hợp lệ, vui lòng thử lại.",
        ) from exc
    except UPSTREAM_ERRORS as exc:
        logger.exception("Upstream failure while answering a query")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Dịch vụ AI hoặc chỉ mục tạm thời không khả dụng, vui lòng thử lại.",
        ) from exc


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
