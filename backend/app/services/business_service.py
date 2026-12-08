from typing import List, Optional
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.config.security import hash_password
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.tenant_context import TenantContext
from app.models.membership import Membership, MembershipRole
from app.repositories.audit_repo import AuditRepository
from app.repositories.business_repo import BusinessRepository
from app.repositories.user_repo import UserRepository
from app.schemas.business import (
    BranchResponse,
    BusinessCreateRequest,
    BusinessDetailResponse,
    BusinessSummaryResponse,
    BusinessUpdateRequest,
    StaffInviteRequest,
    StaffMemberResponse,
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

    async def _require_owner_editable(
        self, tenant: TenantContext, business_id: uuid.UUID
    ) -> None:
        if business_id != tenant.business_id:
            raise ForbiddenError(
                "Requested business_id does not match active X-Business-ID context"
            )
        if tenant.role != MembershipRole.OWNER:
            raise ForbiddenError("Only business owners can manage store settings or staff")
        user = await UserRepository(self.db).get_by_id(tenant.user_id)
        if user is not None and user.email.lower() == "demo@easybiz.in":
            raise ForbiddenError("Demo store settings and staff are read-only")

    async def list_staff(
        self, tenant: TenantContext, business_id: uuid.UUID
    ) -> List[StaffMemberResponse]:
        if business_id != tenant.business_id:
            raise ForbiddenError(
                "Requested business_id does not match active X-Business-ID context"
            )
        if tenant.role != MembershipRole.OWNER:
            raise ForbiddenError("Only business owners can view store staff")

        rows = await self.businesses.list_staff(business_id)
        return [
            StaffMemberResponse(
                membership_id=membership.id,
                user_id=user.id,
                name=user.name,
                email=user.email,
                phone=user.phone,
                role=membership.role,
                is_active=membership.is_active,
                created_at=membership.created_at,
            )
            for membership, user in rows
        ]

    async def invite_or_create_staff(
        self,
        tenant: TenantContext,
        business_id: uuid.UUID,
        payload: StaffInviteRequest,
        *,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> StaffMemberResponse:
        await self._require_owner_editable(tenant, business_id)

        user_repo = UserRepository(self.db)
        user = await user_repo.get_by_email(payload.email)
        created_new_user = False

        if user is None:
            user = await user_repo.create(
                name=payload.name,
                email=payload.email,
                phone=payload.phone,
                password_hash=hash_password(payload.password),
            )
            created_new_user = True
        elif not user.is_active:
            user.is_active = True

        existing_membership = await self.businesses.get_membership_by_user(
            business_id, user.id
        )
        if existing_membership is not None:
            if existing_membership.is_active:
                raise ConflictError("User is already an active staff member of this store")
            existing_membership.is_active = True
            existing_membership.role = payload.role
            membership = existing_membership
        else:
            membership = Membership(
                user_id=user.id,
                business_id=business_id,
                role=payload.role,
                is_active=True,
            )
            self.db.add(membership)
            await self.db.flush()

        await self.audit.append(
            action="staff.added",
            entity_type="membership",
            entity_id=str(membership.id),
            business_id=business_id,
            user_id=tenant.user_id,
            details={
                "staff_email": user.email,
                "role": payload.role.value,
                "created_user": created_new_user,
            },
            request_id=request_id,
            ip_address=ip_address,
        )
        await self.db.commit()
        await self.db.refresh(membership)

        return StaffMemberResponse(
            membership_id=membership.id,
            user_id=user.id,
            name=user.name,
            email=user.email,
            phone=user.phone,
            role=membership.role,
            is_active=membership.is_active,
            created_at=membership.created_at,
        )

    async def revoke_staff(
        self,
        tenant: TenantContext,
        business_id: uuid.UUID,
        membership_id: uuid.UUID,
        *,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> StaffMemberResponse:
        await self._require_owner_editable(tenant, business_id)

        membership = await self.businesses.get_membership_by_id(
            business_id, membership_id
        )
        if membership is None:
            raise NotFoundError("Staff member not found")
        if (
            membership.user_id == tenant.user_id
            or membership.role == MembershipRole.OWNER
        ):
            raise ForbiddenError("Store owner access cannot be revoked")

        membership.is_active = False
        user = await UserRepository(self.db).get_by_id(membership.user_id)
        if user is None:
            raise NotFoundError("Staff user not found")

        await self.audit.append(
            action="staff.revoked",
            entity_type="membership",
            entity_id=str(membership.id),
            business_id=business_id,
            user_id=tenant.user_id,
            details={"staff_email": user.email, "role": membership.role.value},
            request_id=request_id,
            ip_address=ip_address,
        )
        await self.db.commit()
        await self.db.refresh(membership)

        return StaffMemberResponse(
            membership_id=membership.id,
            user_id=user.id,
            name=user.name,
            email=user.email,
            phone=user.phone,
            role=membership.role,
            is_active=membership.is_active,
            created_at=membership.created_at,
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

    async def _require_owner_editable(
        self, tenant: TenantContext, business_id: uuid.UUID
    ) -> None:
        if business_id != tenant.business_id:
            raise ForbiddenError(
                "Requested business_id does not match active X-Business-ID context"
            )
        if tenant.role != MembershipRole.OWNER:
            raise ForbiddenError("Only business owners can manage store settings or staff")
        user = await UserRepository(self.db).get_by_id(tenant.user_id)
        if user is not None and user.email.lower() == "demo@easybiz.in":
            raise ForbiddenError("Demo store settings and staff are read-only")

    async def list_staff(
        self, tenant: TenantContext, business_id: uuid.UUID
    ) -> List[StaffMemberResponse]:
        if business_id != tenant.business_id:
            raise ForbiddenError(
                "Requested business_id does not match active X-Business-ID context"
            )
        if tenant.role != MembershipRole.OWNER:
            raise ForbiddenError("Only business owners can view store staff")

        rows = await self.businesses.list_staff(business_id)
        return [
            StaffMemberResponse(
                membership_id=membership.id,
                user_id=user.id,
                name=user.name,
                email=user.email,
                phone=user.phone,
                role=membership.role,
                is_active=membership.is_active,
                created_at=membership.created_at,
            )
            for membership, user in rows
        ]

    async def invite_or_create_staff(
        self,
        tenant: TenantContext,
        business_id: uuid.UUID,
        payload: StaffInviteRequest,
        *,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> StaffMemberResponse:
        await self._require_owner_editable(tenant, business_id)

        user_repo = UserRepository(self.db)
        user = await user_repo.get_by_email(payload.email)
        created_new_user = False

        if user is None:
            user = await user_repo.create(
                name=payload.name,
                email=payload.email,
                phone=payload.phone,
                password_hash=hash_password(payload.password),
            )
            created_new_user = True
        elif not user.is_active:
            user.is_active = True

        existing_membership = await self.businesses.get_membership_by_user(
            business_id, user.id
        )
        if existing_membership is not None:
            if existing_membership.is_active:
                raise ConflictError("User is already an active staff member of this store")
            existing_membership.is_active = True
            existing_membership.role = payload.role
            membership = existing_membership
        else:
            membership = Membership(
                user_id=user.id,
                business_id=business_id,
                role=payload.role,
                is_active=True,
            )
            self.db.add(membership)
            await self.db.flush()

        await self.audit.append(
            action="staff.added",
            entity_type="membership",
            entity_id=str(membership.id),
            business_id=business_id,
            user_id=tenant.user_id,
            details={
                "staff_email": user.email,
                "role": payload.role.value,
                "created_user": created_new_user,
            },
            request_id=request_id,
            ip_address=ip_address,
        )
        await self.db.commit()
        await self.db.refresh(membership)

        return StaffMemberResponse(
            membership_id=membership.id,
            user_id=user.id,
            name=user.name,
            email=user.email,
            phone=user.phone,
            role=membership.role,
            is_active=membership.is_active,
            created_at=membership.created_at,
        )

    async def revoke_staff(
        self,
        tenant: TenantContext,
        business_id: uuid.UUID,
        membership_id: uuid.UUID,
        *,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> StaffMemberResponse:
        await self._require_owner_editable(tenant, business_id)

        membership = await self.businesses.get_membership_by_id(
            business_id, membership_id
        )
        if membership is None:
            raise NotFoundError("Staff member not found")
        if (
            membership.user_id == tenant.user_id
            or membership.role == MembershipRole.OWNER
        ):
            raise ForbiddenError("Store owner access cannot be revoked")

        membership.is_active = False
        user = await UserRepository(self.db).get_by_id(membership.user_id)
        if user is None:
            raise NotFoundError("Staff user not found")

        await self.audit.append(
            action="staff.revoked",
            entity_type="membership",
            entity_id=str(membership.id),
            business_id=business_id,
            user_id=tenant.user_id,
            details={"staff_email": user.email, "role": membership.role.value},
            request_id=request_id,
            ip_address=ip_address,
        )
        await self.db.commit()
        await self.db.refresh(membership)

        return StaffMemberResponse(
            membership_id=membership.id,
            user_id=user.id,
            name=user.name,
            email=user.email,
            phone=user.phone,
            role=membership.role,
            is_active=membership.is_active,
            created_at=membership.created_at,
        )
