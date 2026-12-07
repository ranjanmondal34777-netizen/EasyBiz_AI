from io import BytesIO
from typing import Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet

from app.models.billing import Invoice
from app.models.business import Business


def generate_invoice_pdf(
    business: Business,
    invoice: Invoice,
    customer_name: Optional[str] = None,
    customer_gstin: Optional[str] = None,
) -> bytes:
    """Render a GST-compliant Tax Invoice PDF using ReportLab."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=15 * mm,
        leftMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
    )
    styles = getSampleStyleSheet()
    elements = []

    title = Paragraph(
        f"<b>TAX INVOICE</b> — {invoice.invoice_number or 'DRAFT'}",
        styles["Title"],
    )
    elements.append(title)
    elements.append(Spacer(1, 6))

    biz_info = (
        f"<b>{business.name}</b><br/>"
        f"GSTIN: {business.gstin or 'Unregistered'}<br/>"
        f"Address: {business.address or 'N/A'}"
    )
    cust_info = (
        f"<b>Bill To: {customer_name or 'Walk-in Customer'}</b><br/>"
        f"Customer GSTIN: {customer_gstin or 'N/A'}<br/>"
        f"Place of Supply (State Code): {invoice.place_of_supply_state}<br/>"
        f"Invoice Date: {invoice.invoice_date.isoformat()} | "
        f"Due: {invoice.due_date.isoformat() if invoice.due_date else 'On Receipt'}<br/>"
        f"Status: {invoice.status.value.upper()} ({invoice.pricing_mode.value})"
    )

    meta_table = Table(
        [[Paragraph(biz_info, styles["Normal"]), Paragraph(cust_info, styles["Normal"])]],
        colWidths=[90 * mm, 90 * mm],
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.grey),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(meta_table)
    elements.append(Spacer(1, 10))

    table_data = [
        [
            "#",
            "Description",
            "HSN/SAC",
            "Qty",
            "Rate (INR)",
            "Taxable",
            "GST %",
            "Tax Amt",
            "Total (INR)",
        ]
    ]
    for idx, item in enumerate(invoice.items, start=1):
        tax_amt = item.cgst_amount + item.sgst_amount + item.igst_amount
        table_data.append(
            [
                str(idx),
                item.description[:32],
                item.hsn_sac or "-",
                f"{item.quantity}",
                f"{item.unit_price:.2f}",
                f"{item.taxable_amount:.2f}",
                f"{item.tax_rate:.2f}%",
                f"{tax_amt:.2f}",
                f"{item.line_total:.2f}",
            ]
        )

    items_table = Table(
        table_data,
        colWidths=[
            8 * mm,
            45 * mm,
            18 * mm,
            15 * mm,
            20 * mm,
            20 * mm,
            15 * mm,
            17 * mm,
            22 * mm,
        ],
    )
    items_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a8a")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ALIGN", (3, 1), (-1, -1), "RIGHT"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(items_table)
    elements.append(Spacer(1, 10))

    summary_rows = [
        ["Taxable Value (Net Subtotal)", f"INR {invoice.subtotal - invoice.discount_total:.2f}"],
        ["CGST Total", f"INR {invoice.cgst_total:.2f}"],
        ["SGST Total", f"INR {invoice.sgst_total:.2f}"],
        ["IGST Total", f"INR {invoice.igst_total:.2f}"],
        ["Grand Total", f"INR {invoice.grand_total:.2f}"],
        ["Amount Paid", f"INR {invoice.amount_paid:.2f}"],
        ["Balance Due", f"INR {invoice.balance_due:.2f}"],
    ]
    summary_table = Table(summary_rows, colWidths=[125 * mm, 55 * mm])
    summary_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("FONTNAME", (0, 4), (-1, 4), "Helvetica-Bold"),
                ("FONTNAME", (0, 6), (-1, 6), "Helvetica-Bold"),
                ("BACKGROUND", (0, 4), (-1, 4), colors.HexColor("#eef4ff")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(summary_table)
    elements.append(Spacer(1, 14))
    elements.append(
        Paragraph(
            "Generated deterministically by EasyBiz AI · All amounts in INR",
            styles["Italic"],
        )
    )

    doc.build(elements)
    return buffer.getvalue()
