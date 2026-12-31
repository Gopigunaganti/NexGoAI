import asyncio
from uuid import uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models import User
from backend.repositories import users
from backend.core.security import hash_password, verify_password


class DuplicateEmailError(ValueError):
    pass


class InvalidCredentialsError(ValueError):
    pass


async def register_user(db: AsyncSession, email: str, password: str) -> User:
    normalized_email = email.strip().lower()
    existing_user = await users.get_user_by_email(db, normalized_email)
    if existing_user is not None:
        raise DuplicateEmailError

    password_hash = await asyncio.to_thread(hash_password, password)
    user = User(
        id=str(uuid4()),
        email=normalized_email,
        password_hash=password_hash,
        is_active=True,
    )
    try:
        await users.create_user(db, user)
    except IntegrityError as exc:
        raise DuplicateEmailError from exc
    return user


async def authenticate_user(
    db: AsyncSession,
    email: str,
    password: str,
) -> User:
    normalized_email = email.strip().lower()
    user = await users.get_user_by_email(db, normalized_email)
    if user is None:
        raise InvalidCredentialsError

    password_matches = await asyncio.to_thread(
        verify_password,
        password,
        user.password_hash,
    )
    if not password_matches or not user.is_active:
        raise InvalidCredentialsError
    return user
