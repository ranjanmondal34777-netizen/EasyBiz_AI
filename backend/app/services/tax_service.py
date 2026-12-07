from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from app.core.exceptions import AppException
from app.models.billing import PricingMode

TWO_PLACES = Decimal("0.01")

CONFIGURABLE_GST_SLABS = (
    Decimal("0.00"),
    Decimal("5.00"),
    Decimal("12.00"),
    Decimal("18.00"),
    Decimal("28.00"),
)


def q2(value: Decimal) -> Decimal:
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def extract_state_code_from_gstin(gstin: Optional[str]) -> Optional[str]:
    if gstin and len(gstin.strip()) >= 2 and gstin.strip()[:2].isdigit():
        return gstin.strip()[:2]
    return None


@dataclass(frozen=True)
class LineTaxBreakdown:
    taxable_amount: Decimal
    cgst_amount: Decimal
    sgst_amount: Decimal
    igst_amount: Decimal
    line_total: Decimal


class GstTaxService:
    """Deterministic Indian GST calculator supporting CGST+SGST and IGST."""

    @staticmethod
    def is_intra_state(
        business_gstin: Optional[str],
        place_of_supply_state: str,
    ) -> bool:
        business_state = extract_state_code_from_gstin(business_gstin)
        if not business_state:
            # Default to intra-state if business has no GSTIN configured
            return True
        return business_state == place_of_supply_state.strip().upper()

    @classmethod
    def calculate_line(
        cls,
        *,
        quantity: Decimal,
        unit_price: Decimal,
        discount_amount: Decimal,
        tax_rate: Decimal,
        pricing_mode: PricingMode,
        intra_state: bool,
    ) -> LineTaxBreakdown:
        gross = q2(quantity * unit_price)
        if discount_amount > gross:
            raise AppException(
                message="Line discount cannot exceed line gross amount",
                status_code=422,
                code="invalid_discount",
            )

        if pricing_mode == PricingMode.TAX_INCLUSIVE:
            net_inclusive = q2(gross - discount_amount)
            divisor = Decimal("1.00") + (tax_rate / Decimal("100"))
            taxable_amount = q2(net_inclusive / divisor)
            total_tax = q2(net_inclusive - taxable_amount)
            line_total = net_inclusive
        else:
            taxable_amount = q2(gross - discount_amount)
            total_tax = q2(taxable_amount * tax_rate / Decimal("100"))
            line_total = q2(taxable_amount + total_tax)

        if intra_state:
            cgst_amount = q2(total_tax / Decimal("2"))
            sgst_amount = q2(total_tax - cgst_amount)
            igst_amount = Decimal("0.00")
        else:
            cgst_amount = Decimal("0.00")
            sgst_amount = Decimal("0.00")
            igst_amount = total_tax

        return LineTaxBreakdown(
            taxable_amount=taxable_amount,
            cgst_amount=cgst_amount,
            sgst_amount=sgst_amount,
            igst_amount=igst_amount,
            line_total=line_total,
        )
