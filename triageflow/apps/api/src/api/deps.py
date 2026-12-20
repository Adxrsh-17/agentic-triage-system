"""FastAPI Dependency Injection Providers."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.src.core.database import get_db
from apps.api.src.core.errors import ForbiddenException, UnauthorizedException
from apps.api.src.core.security import decode_token
from apps.api.src.models.user import User
from apps.api.src.repositories.user_repository import UserRepository

security_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    auth: Annotated[HTTPAuthorizationCredentials | None, Depends(security_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    """Validate Bearer JWT access token and return active User instance."""
    if not auth or not auth.credentials:
        raise UnauthorizedException("Authorization header with Bearer token required.")

    payload = decode_token(auth.credentials)
    if not payload or payload.get("type") != "access":
        raise UnauthorizedException("Invalid or expired access token.")

    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedException("Malformed token subject.")

    user_repo = UserRepository(db)
    user = await user_repo.get_by_id(user_id)
    if not user:
        raise UnauthorizedException("User no longer exists.")

    return user


async def get_current_tenant_id(
    current_user: Annotated[User, Depends(get_current_user)],
) -> str:
    """Extract tenant_id from authenticated user session."""
    return current_user.tenant_id


def require_roles(*allowed_roles: str):
    """Enforce Role-Based Access Control (RBAC)."""
    async def role_checker(
        user: Annotated[User, Depends(get_current_user)],
    ) -> User:
        if user.role not in allowed_roles:
            raise ForbiddenException(
                f"Role '{user.role}' lacks permission. Required role: {', '.join(allowed_roles)}."
            )
        return user

    return role_checker
