from dataclasses import dataclass
from typing import Optional
import uuid

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.security import decode_token
from app.core.exceptions import AppException, ForbiddenError, UnauthorizedError
from app.database.session import get_db
from app.models.business import Business
from app.models.membership import Membership, MembershipRole
from app.models.user import User

_bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class TenantContext:
    """Verified multi-tenant execution context derived from JWT + active membership."""

    user_id: uuid.UUID
    business_id: uuid.UUID
    role: MembershipRole


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Authenticate Bearer JWT and return the active User."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Missing or invalid authorization header")

    try:
        payload = decode_token(credentials.credentials)
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Invalid or expired access token") from exc

    if payload.get("type") != "access":
        raise UnauthorizedError("Invalid token type")

    sub = payload.get("sub")
    if not sub:
        raise UnauthorizedError("Token missing subject")

    try:
        user_id = uuid.UUID(str(sub))
    except ValueError as exc:
        raise UnauthorizedError("Invalid token subject") from exc

    stmt = select(User).where(User.id == user_id, User.is_active.is_(True))
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    if user is None:
        raise UnauthorizedError("User not found or inactive")

    return user


async def get_tenant_context(
    x_business_id: Optional[str] = Header(default=None, alias="X-Business-ID"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TenantContext:
    """Extract X-Business-ID, verify active membership, and return TenantContext."""
    if not x_business_id:
        raise AppException(
            message="X-Business-ID header is required",
            status_code=400,
            code="missing_business_header",
        )

    try:
        business_id = uuid.UUID(x_business_id)
    except ValueError as exc:
        raise AppException(
            message="X-Business-ID must be a valid UUID",
            status_code=400,
            code="invalid_business_header",
        ) from exc

    stmt = (
        select(Membership)
        .join(Business, Membership.business_id == Business.id)
        .where(
            Membership.user_id == current_user.id,
            Membership.business_id == business_id,
            Membership.is_active.is_(True),
            Business.is_active.is_(True),
        )
    )
    result = await db.execute(stmt)
    membership = result.scalar_one_or_none()

    if membership is None:
        raise ForbiddenError("You do not have active access to this business")

    return TenantContext(
        user_id=current_user.id,
        business_id=membership.business_id,
        role=membership.role,
    )
