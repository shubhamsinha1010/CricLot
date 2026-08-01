from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationAppError
from app.core.security import (
    PASSWORD_RESET_EXPIRE_MINUTES,
    create_access_token,
    generate_password_reset_token,
    hash_password,
    hash_password_reset_token,
    verify_password,
)
from app.models import User
from app.repositories import UserRepository
from app.schemas.auth import (
    AuthResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    ResetPasswordRequest,
    SignupRequest,
    UserRead,
)

logger = logging.getLogger(__name__)


class AuthService:
    def __init__(self, session: AsyncSession, settings: Settings | None = None) -> None:
        self._session = session
        self._settings = settings or get_settings()
        self._users = UserRepository(session)

    async def signup(self, payload: SignupRequest) -> AuthResponse:
        existing = await self._users.get_by_username(payload.username)
        if existing is not None:
            raise ConflictError("Username already taken")
        user = User(
            username=payload.username,
            password_hash=hash_password(payload.password),
        )
        created = await self._users.create(user)
        return self._auth_response(created)

    async def login(self, payload: LoginRequest) -> AuthResponse:
        user = await self._users.get_by_username(payload.username)
        if user is None or not verify_password(payload.password, user.password_hash):
            raise ForbiddenError("Invalid username or password")
        return self._auth_response(user)

    async def forgot_password(
        self, payload: ForgotPasswordRequest
    ) -> ForgotPasswordResponse:
        """Issue a one-time recovery code. Token returned in API only when configured."""
        generic = (
            "If that username exists, a one-time recovery code was issued. "
            "It expires in 30 minutes."
        )
        user = await self._users.get_by_username(payload.username)
        if user is None:
            return ForgotPasswordResponse(message=generic)

        token = generate_password_reset_token()
        user.password_reset_token_hash = hash_password_reset_token(token)
        user.password_reset_expires_at = datetime.now(timezone.utc) + timedelta(
            minutes=PASSWORD_RESET_EXPIRE_MINUTES
        )
        await self._session_flush()
        logger.info(
            "Password reset issued for user_id=%s username=%s",
            user.id,
            user.username,
        )
        if not self._settings.expose_password_reset_token:
            # Public deploy: do not return the token (wire email / admin channel later)
            return ForgotPasswordResponse(message=generic)

        return ForgotPasswordResponse(
            message=(
                "Copy this one-time recovery code now — it won’t be shown again. "
                f"It expires in {PASSWORD_RESET_EXPIRE_MINUTES} minutes."
            ),
            reset_token=token,
            expires_in_minutes=PASSWORD_RESET_EXPIRE_MINUTES,
        )

    async def reset_password(self, payload: ResetPasswordRequest) -> AuthResponse:
        token_hash = hash_password_reset_token(payload.token.strip())
        user = await self._users.get_by_reset_token_hash(token_hash)
        if user is None:
            raise ValidationAppError("Invalid or expired recovery code")

        expires = user.password_reset_expires_at
        if expires is not None and expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if expires is None or expires <= datetime.now(timezone.utc):
            user.password_reset_token_hash = None
            user.password_reset_expires_at = None
            await self._session_flush()
            raise ValidationAppError("Invalid or expired recovery code")

        user.password_hash = hash_password(payload.new_password)
        user.password_reset_token_hash = None
        user.password_reset_expires_at = None
        await self._session_flush()
        return self._auth_response(user)

    async def get_user(self, user_id: int) -> UserRead:
        user = await self._users.get(user_id)
        if user is None:
            raise NotFoundError("User not found")
        return UserRead.model_validate(user)

    async def _session_flush(self) -> None:
        await self._session.flush()

    @staticmethod
    def _auth_response(user: User) -> AuthResponse:
        token = create_access_token(user_id=user.id, username=user.username)
        return AuthResponse(
            access_token=token,
            user=UserRead.model_validate(user),
        )
