from typing import Any, Dict, Optional
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import sanitize_sensitive_data
from app.models.audit_log import AuditLog


class AuditRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def append(
        self,
        *,
        action: str,
        entity_type: str,
        entity_id: Optional[str] = None,
        business_id: Optional[uuid.UUID] = None,
        user_id: Optional[uuid.UUID] = None,
        details: Optional[Dict[str, Any]] = None,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> AuditLog:
        """Append an immutable, secret-sanitized audit log record."""
        clean_details = sanitize_sensitive_data(details) if details is not None else None
        entry = AuditLog(
            business_id=business_id,
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=clean_details,
            request_id=request_id,
            ip_address=ip_address,
        )
        self.db.add(entry)
        await self.db.flush()
        return entry
