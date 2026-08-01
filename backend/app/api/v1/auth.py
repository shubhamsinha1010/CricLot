from fastapi import APIRouter, status

from app.api.deps import CurrentUser, DbSession
from app.core.rate_limit import LimitAuth, LimitGlobalApi
from app.schemas.auth import (
    AuthResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    ResetPasswordRequest,
    SignupRequest,
    UserRead,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def signup(
    payload: SignupRequest,
    db: DbSession,
    _: LimitAuth,
    __: LimitGlobalApi,
) -> AuthResponse:
    return await AuthService(db).signup(payload)


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest,
    db: DbSession,
    _: LimitAuth,
    __: LimitGlobalApi,
) -> AuthResponse:
    return await AuthService(db).login(payload)


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
async def forgot_password(
    payload: ForgotPasswordRequest,
    db: DbSession,
    _: LimitAuth,
    __: LimitGlobalApi,
) -> ForgotPasswordResponse:
    return await AuthService(db).forgot_password(payload)


@router.post("/reset-password", response_model=AuthResponse)
async def reset_password(
    payload: ResetPasswordRequest,
    db: DbSession,
    _: LimitAuth,
    __: LimitGlobalApi,
) -> AuthResponse:
    return await AuthService(db).reset_password(payload)


@router.get("/me", response_model=UserRead)
async def me(user: CurrentUser, _: LimitGlobalApi) -> UserRead:
    return UserRead.model_validate(user)
