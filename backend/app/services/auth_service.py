from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from app.models import User
from app.repositories import UserRepository
from app.schemas.auth import AuthResponse, LoginRequest, SignupRequest, UserRead


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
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

    async def get_user(self, user_id: int) -> UserRead:
        user = await self._users.get(user_id)
        if user is None:
            raise NotFoundError("User not found")
        return UserRead.model_validate(user)

    @staticmethod
    def _auth_response(user: User) -> AuthResponse:
        token = create_access_token(user_id=user.id, username=user.username)
        return AuthResponse(
            access_token=token,
            user=UserRead.model_validate(user),
        )
