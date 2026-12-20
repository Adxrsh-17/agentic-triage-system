"""Authentication Service handling credential checks, account lockout, and token lifecycles."""

import logging
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.src.core.config import settings
from apps.api.src.core.errors import ForbiddenException, UnauthorizedException
from apps.api.src.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    verify_password,
)
from apps.api.src.repositories.user_repository import UserRepository
from apps.api.src.schemas.auth import LoginRequest, TokenResponse

logger = logging.getLogger("triageflow.auth_service")


class AuthService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.user_repo = UserRepository(db)

    async def authenticate(self, req: LoginRequest) -> tuple[TokenResponse, str]:
        """Authenticate user credentials and issue tokens.

        Returns:
            (TokenResponse, refresh_token)
        """
        user = await self.user_repo.get_by_email(req.email)
        if not user:
            raise UnauthorizedException("Invalid email or password.")

        # Check account lockout
        if user.locked_until:
            locked = user.locked_until
            if locked.tzinfo is None:
                locked = locked.replace(tzinfo=UTC)
            now = datetime.now(UTC)
            if now < locked:
                diff_mins = int((locked - now).total_seconds() / 60) + 1
                raise ForbiddenException(
                    f"Account locked due to repeated failed logins. Please retry in {diff_mins} minute(s)."
                )
            else:
                # Lockout period expired: reset counter
                await self.user_repo.reset_failed_logins(user)

        # Validate password
        if not verify_password(req.password, user.password_hash):
            await self.user_repo.record_failed_login(user)
            remaining = max(0, 5 - user.failed_login_attempts)
            if remaining == 0:
                raise ForbiddenException("Account locked due to 5 consecutive failed logins. Try again in 15 minutes.")
            raise UnauthorizedException(f"Invalid email or password. {remaining} attempt(s) remaining before lockout.")

        # Successful login: reset failed counters
        if user.failed_login_attempts > 0:
            await self.user_repo.reset_failed_logins(user)

        # Generate tokens
        token_data = {
            "sub": user.id,
            "tenant_id": user.tenant_id,
            "role": user.role,
            "email": user.email,
        }
        access_token = create_access_token(token_data)
        refresh_token = create_refresh_token(token_data)

        response = TokenResponse(
            access_token=access_token,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user_id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            tenant_id=user.tenant_id,
        )
        return response, refresh_token

    async def refresh_tokens(self, refresh_token: str) -> tuple[TokenResponse, str]:
        """Validate refresh token and issue rotated new token pair."""
        payload = decode_token(refresh_token)
        if not payload or payload.get("type") != "refresh":
            raise UnauthorizedException("Invalid or expired refresh token.")

        user_id = payload.get("sub")
        if not user_id:
            raise UnauthorizedException("Invalid or expired refresh token.")

        user = await self.user_repo.get_by_id(str(user_id))
        if not user:
            raise UnauthorizedException("User associated with token no longer exists.")

        token_data = {
            "sub": user.id,
            "tenant_id": user.tenant_id,
            "role": user.role,
            "email": user.email,
        }
        new_access = create_access_token(token_data)
        new_refresh = create_refresh_token(token_data)

        resp = TokenResponse(
            access_token=new_access,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user_id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            tenant_id=user.tenant_id,
        )
        return resp, new_refresh
