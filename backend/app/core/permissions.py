from typing import Callable, Iterable

from fastapi import Depends

from app.core.exceptions import ForbiddenError
from app.core.tenant_context import TenantContext, get_tenant_context
from app.models.membership import MembershipRole


def require_roles(
    *allowed_roles: MembershipRole,
) -> Callable[[TenantContext], TenantContext]:
    """Dependency factory enforcing that the active membership has one of allowed_roles."""

    allowed_set = set(allowed_roles)

    async def _check_roles(
        tenant: TenantContext = Depends(get_tenant_context),
    ) -> TenantContext:
        if tenant.role not in allowed_set:
            raise ForbiddenError(
                f"Role '{tenant.role.value}' is not permitted for this action"
            )
        return tenant

    return _check_roles


def has_any_role(role: MembershipRole, allowed: Iterable[MembershipRole]) -> bool:
    return role in set(allowed)
