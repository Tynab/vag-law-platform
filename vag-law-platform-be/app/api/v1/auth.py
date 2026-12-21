from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limit import FailedAttemptLimiter
from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.models.user import User
from app.schemas.auth import Token, UserCreate, UserRead
from app.services.activity import record_activity

router = APIRouter(prefix="/auth", tags=["Authentication"])
failed_logins = FailedAttemptLimiter(
    settings.login_max_failed_attempts, settings.login_lockout_window_seconds
)


@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
async def register(payload: UserCreate, db: AsyncSession = Depends(get_db)) -> Token:
    email = payload.email.lower().strip()
    existing = await db.scalar(select(User).where(User.email == email))
    if existing:
        raise HTTPException(status_code=409, detail="Email đã được sử dụng.")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError:
        # Two concurrent registrations with the same e-mail.
        await db.rollback()
        raise HTTPException(status_code=409, detail="Email đã được sử dụng.") from None
    await record_activity(
        db,
        user_id=user.id,
        action="user.registered",
        resource_type="user",
        resource_id=str(user.id),
    )
    await db.commit()
    await db.refresh(user)
    return Token(
        access_token=create_access_token(user.id, user.token_version),
        user=UserRead.model_validate(user),
    )


@router.post("/login", response_model=Token)
async def login(
    form: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
) -> Token:
    email = form.username.lower().strip()
    retry_after = failed_logins.retry_after(email)
    if retry_after:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Đăng nhập sai quá nhiều lần, vui lòng thử lại sau.",
            headers={"Retry-After": str(retry_after)},
        )
    user = await db.scalar(select(User).where(User.email == email))
    password_ok = verify_password(form.password, user.hashed_password if user else None)
    if user is None or not password_ok:
        failed_logins.record_failure(email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email hoặc mật khẩu không đúng.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Tài khoản đã bị khóa.")
    failed_logins.reset(email)
    await record_activity(
        db,
        user_id=user.id,
        action="user.logged_in",
        resource_type="user",
        resource_id=str(user.id),
    )
    await db.commit()
    return Token(
        access_token=create_access_token(user.id, user.token_version),
        user=UserRead.model_validate(user),
    )


@router.get("/me", response_model=UserRead)
async def me(current_user: User = Depends(get_current_user)) -> User:
    return current_user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Revoke every access token issued to the current user so far (all devices)."""
    current_user.token_version += 1
    await record_activity(
        db,
        user_id=current_user.id,
        action="user.logged_out",
        resource_type="user",
        resource_id=str(current_user.id),
    )
    await db.commit()
