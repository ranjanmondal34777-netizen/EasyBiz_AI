from typing import List, Optional
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.tenant_context import TenantContext
from app.models.membership import MembershipRole
from app.repositories.audit_repo import AuditRepository
from app.repositories.business_repo import BusinessRepository
from app.repositories.user_repo import UserRepository
from app.schemas.business import (
    BranchResponse,
    BusinessCreateRequest,
    BusinessDetailResponse,
    BusinessSummaryResponse,
    BusinessUpdateRequest,
)


class BusinessService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.businesses = BusinessRepository(db)
        self.audit = AuditRepository(db)

    async def list_user_businesses(
        self, user_id: uuid.UUID
    ) -> List[BusinessSummaryResponse]:
        rows = await self.businesses.list_for_user(user_id)
        return [
            BusinessSummaryResponse(
                id=business.id,
                name=business.name,
                business_type=business.business_type,
                gstin=business.gstin,
                upi_id=business.upi_id,
                address=business.address,
                currency=business.currency,
                timezone=business.timezone,
                role=role,
                is_active=business.is_active,
                created_at=business.created_at,
            )
            for business, role in rows
        ]

    async def create_business(
        self,
        user_id: uuid.UUID,
        payload: BusinessCreateRequest,
        *,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> BusinessDetailResponse:
        business, branch, membership = (
            await self.businesses.create_with_default_branch_and_owner(
                owner_user_id=user_id,
                name=payload.name,
                business_type=payload.business_type,
                gstin=payload.gstin,
                upi_id=payload.upi_id,
                address=payload.address,
                default_branch_name=payload.default_branch_name,
                branch_address=payload.branch_address,
            )
        )

        await self.audit.append(
            action="business.created",
            entity_type="business",
            entity_id=str(business.id),
            business_id=business.id,
            user_id=user_id,
            details={
                "business_name": business.name,
                "business_type": business.business_type,
                "default_branch_id": str(branch.id),
                "default_branch_name": branch.name,
                "owner_role": membership.role.value,
            },
            request_id=request_id,
            ip_address=ip_address,
        )

        await self.db.commit()
        await self.db.refresh(business)
        await self.db.refresh(branch)

        return BusinessDetailResponse(
            id=business.id,
            name=business.name,
            business_type=business.business_type,
            gstin=business.gstin,
            upi_id=business.upi_id,
            address=business.address,
            currency=business.currency,
            timezone=business.timezone,
            role=membership.role,
            is_active=business.is_active,
            created_at=business.created_at,
            branches=[BranchResponse.model_validate(branch)],
        )

    async def get_business_detail(
        self, tenant: TenantContext, business_id: uuid.UUID
    ) -> BusinessDetailResponse:
        if business_id != tenant.business_id:
            raise ForbiddenError(
                "Requested business_id does not match active X-Business-ID context"
            )

        business = await self.businesses.get_for_tenant(tenant)
        if business is None:
            raise NotFoundError("Business not found")

        return BusinessDetailResponse(
            id=business.id,
            name=business.name,
            business_type=business.business_type,
            gstin=business.gstin,
            upi_id=business.upi_id,
            address=business.address,
            currency=business.currency,
            timezone=business.timezone,
            role=tenant.role,
            is_active=business.is_active,
            created_at=business.created_at,
            branches=[BranchResponse.model_validate(b) for b in business.branches],
        )

    async def update_business(
        self,
        tenant: TenantContext,
        business_id: uuid.UUID,
        payload: BusinessUpdateRequest,
        *,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> BusinessDetailResponse:
        if business_id != tenant.business_id:
            raise ForbiddenError(
                "Requested business_id does not match active X-Business-ID context"
            )
        if tenant.role != MembershipRole.OWNER:
            raise ForbiddenError("Only business owners can update store settings")

        user = await UserRepository(self.db).get_by_id(tenant.user_id)
        if user is not None and user.email.lower() == "demo@easybiz.in":
            raise ForbiddenError("Demo store settings are read-only")

        business = await self.businesses.get_for_tenant(tenant)
        if business is None:
            raise NotFoundError("Business not found")

        updates = payload.model_dump(exclude_unset=True)
        for field, value in updates.items():
            setattr(business, field, value)

        await self.audit.append(
            action="business.updated",
            entity_type="business",
            entity_id=str(business.id),
            business_id=business.id,
            user_id=tenant.user_id,
            details={"updated_fields": sorted(updates.keys())},
            request_id=request_id,
            ip_address=ip_address,
        )

        await self.db.commit()
        await self.db.refresh(business)

        return BusinessDetailResponse(
            id=business.id,
            name=business.name,
            business_type=business.business_type,
            gstin=business.gstin,
            upi_id=business.upi_id,
            address=business.address,
            currency=business.currency,
            timezone=business.timezone,
            role=tenant.role,
            is_active=business.is_active,
            created_at=business.created_at,
            branches=[BranchResponse.model_validate(b) for b in business.branches],
        )
