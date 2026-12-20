from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.activity import Activity


async def record_activity(
    db: AsyncSession,
    *,
    user_id: UUID,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    details: dict | None = None,
) -> Activity:
    activity = Activity(
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details or {},
    )
    db.add(activity)
    return activity
