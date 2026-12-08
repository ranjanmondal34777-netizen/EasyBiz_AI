from typing import Any, Dict, Optional

from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.prompts.system_prompts import sanitize_untrusted_text
from app.agents.tools.base import ToolSpec
from app.agents.tools.customer_tools import InactiveCustomersInput, get_inactive_customers
from app.core.tenant_context import TenantContext
from app.models.membership import MembershipRole
from app.repositories.business_repo import BusinessRepository

MARKETING_ROLES = frozenset({MembershipRole.OWNER, MembershipRole.MANAGER})


class ProposeRetentionCampaignInput(BaseModel):
    inactive_days: int = Field(default=30, ge=1, le=365)
    offer_text: Optional[str] = Field(default=None, max_length=400)


async def propose_retention_campaign(
    tenant: TenantContext, db: AsyncSession, args: ProposeRetentionCampaignInput
) -> Dict[str, Any]:
    inactive_res = await get_inactive_customers(
        tenant, db, InactiveCustomersInput(inactive_days=args.inactive_days, limit=50)
    )
    recipients = inactive_res["customers"]
    if not recipients:
        return {
            "has_proposal": False,
            "reason": f"No inactive customers found beyond {args.inactive_days} days.",
        }

    business = await BusinessRepository(db).get_for_tenant(tenant)
    biz_name = sanitize_untrusted_text(business.name if business else "our store", 120)
    message_body = sanitize_untrusted_text(
        args.offer_text
        or (
            f"Namaste from {biz_name}! We missed seeing you recently. "
            f"Visit us this week and enjoy 10% off on your next purchase!"
        ),
        500,
    )

    return {
        "has_proposal": True,
        "action_type": "send_marketing_campaign",
        "title": f"Customer Retention Offer ({len(recipients)} inactive customers)",
        "summary": (
            f"Send simulated WhatsApp retention offer to {len(recipients)} customer(s) "
            f"inactive for {args.inactive_days}+ days."
        ),
        "proposed_payload": {
            "campaign_title": f"{biz_name} Win-Back Offer",
            "channel": "whatsapp_simulated",
            "inactive_days": args.inactive_days,
            "recipient_count": len(recipients),
            "message_body": message_body,
            "recipients": [
                {
                    "customer_id": r["customer_id"],
                    "name": r["name"],
                    "phone": r["phone"],
                }
                for r in recipients
            ],
        },
    }


MARKETING_TOOLS = (
    ToolSpec(
        name="propose_retention_campaign",
        agent_slug="marketing_agent",
        description="Draft a customer retention offer campaign for inactive customers and create an approval proposal.",
        allowed_roles=MARKETING_ROLES,
        input_schema=ProposeRetentionCampaignInput,
        handler=propose_retention_campaign,  # type: ignore[arg-type]
    ),
)
