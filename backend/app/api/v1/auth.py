from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rate_limit import rate_limit_auth
from app.core.tenant_context import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPair,
    UserResponse,
)
from app.services.auth_service import AuthService
from app.services.demo_seed_service import ensure_demo_store

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _request_meta(request: Request) -> tuple[str | None, str | None]:
    request_id = getattr(request.state, "request_id", None)
    ip_address = request.client.host if request.client else None
    return request_id, ip_address


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_auth)],
)
async def register(
    payload: RegisterRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    request_id, ip_address = _request_meta(request)
    service = AuthService(db)
    return await service.register(
        payload, request_id=request_id, ip_address=ip_address
    )


@router.post(
    "/login",
    response_model=AuthResponse,
    dependencies=[Depends(rate_limit_auth)],
)
async def login(
    payload: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    request_id, ip_address = _request_meta(request)
    service = AuthService(db)
    return await service.login(
        payload, request_id=request_id, ip_address=ip_address
    )


@router.post(
    "/demo-login",
    response_model=AuthResponse,
    dependencies=[Depends(rate_limit_auth)],
)
async def demo_login(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    """Sign into the strictly isolated, pre-seeded Sharma Kirana & General Store demo workspace."""
    request_id, ip_address = _request_meta(request)
    return await ensure_demo_store(
        db, request_id=request_id, ip_address=ip_address
    )


@router.post(
    "/refresh",
    response_model=TokenPair,
    dependencies=[Depends(rate_limit_auth)],
)
async def refresh(
    payload: RefreshRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenPair:
    service = AuthService(db)
    return await service.refresh_tokens(payload.refresh_token)


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)
