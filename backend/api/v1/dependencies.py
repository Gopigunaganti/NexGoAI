import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import APIKeyCookie
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import get_settings
from backend.core.security import ACCESS_TOKEN_COOKIE, decode_access_token
from backend.db.session import get_db
from backend.models import User
from backend.repositories import users


UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
access_token_cookie = APIKeyCookie(
    name=ACCESS_TOKEN_COOKIE,
    auto_error=False,
)


def require_allowed_origin(request: Request) -> None:
    if request.method not in UNSAFE_METHODS:
        return
    origin = request.headers.get("origin")
    if origin not in get_settings().cors_origins:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Request origin is not allowed.",
        )


async def get_current_user(
    token: Optional[str] = Depends(access_token_cookie),
    db: AsyncSession = Depends(get_db),
) -> User:
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    try:
        claims = decode_access_token(token)
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        ) from None

    subject = claims.get("sub")
    if not isinstance(subject, str) or not subject:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    user = await users.get_user_by_id(db, subject)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    return user
