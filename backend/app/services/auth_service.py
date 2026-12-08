from typing import Optional
import uuid

import jwt
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.core.exceptions import ConflictError, UnauthorizedError
from app.repositories.audit_repo import AuditRepository
from app.repositories.user_repo import UserRepository
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    RegisterRequest,
    TokenPair,
    UserResponse,
)


class AuthService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.users = UserRepository(db)
        self.audit = AuditRepository(db)

    async def register(
        self,
        payload: RegisterRequest,
        *,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> AuthResponse:
        existing = await self.users.get_by_email(payload.email)
        if existing is not None:
            raise ConflictError("An account with this email already exists")

        user = await self.users.create(
            name=payload.name,
            email=payload.email,
            phone=payload.phone,
            password_hash=hash_password(payload.password),
        )
        await self.audit.append(
            action="user.registered",
            entity_type="user",
            entity_id=str(user.id),
            user_id=user.id,
            details={"email": user.email},
            request_id=request_id,
            ip_address=ip_address,
        )
        await self.db.commit()
        await self.db.refresh(user)

        return AuthResponse(
            user=UserResponse.model_validate(user),
            tokens=self._issue_tokens(user.id),
        )

    async def login(
        self,
        payload: LoginRequest,
        *,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> AuthResponse:
        if (
            payload.email.strip().lower() == "demo@easybiz.in"
            and payload.password == "EasyBizDemo123!"
        ):
            from app.services.demo_seed_service import ensure_demo_store

            return await ensure_demo_store(
                self.db, request_id=request_id, ip_address=ip_address
            )

        user = await self.users.get_by_email(payload.email)
        if user is None or not verify_password(payload.password, user.password_hash):
            raise UnauthorizedError("Invalid email or password")

        if not user.is_active:
            raise UnauthorizedError("Account is inactive")

        await self.audit.append(
            action="user.logged_in",
            entity_type="user",
            entity_id=str(user.id),
            user_id=user.id,
            request_id=request_id,
            ip_address=ip_address,
        )
        await self.db.commit()

        return AuthResponse(
            user=UserResponse.model_validate(user),
            tokens=self._issue_tokens(user.id),
        )

    async def refresh_tokens(self, refresh_token: str) -> TokenPair:
        try:
            payload = decode_token(refresh_token)
        except jwt.PyJWTError as exc:
            raise UnauthorizedError("Invalid or expired refresh token") from exc

        if payload.get("type") != "refresh":
            raise UnauthorizedError("Invalid token type")

        sub = payload.get("sub")
        if not sub:
            raise UnauthorizedError("Token missing subject")

        try:
            user_id = uuid.UUID(str(sub))
        except ValueError as exc:
            raise UnauthorizedError("Invalid token subject") from exc

        user = await self.users.get_by_id(user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError("User not found or inactive")

        return self._issue_tokens(user.id)

    @staticmethod
    def _issue_tokens(user_id: uuid.UUID) -> TokenPair:
        subject = str(user_id)
        return TokenPair(
            access_token=create_access_token(subject=subject),
            refresh_token=create_refresh_token(subject=subject),
        )
