import { MessageCircle, Printer, Receipt, X } from "lucide-react";

import { ModalPortal } from "../../components/common/ModalPortal";
import type { BusinessSummary, PaymentMethod, Sale } from "../../types/api";
import { formatDateTimeIST, formatINR, formatQty } from "../../utils/format";
import { formatWhatsAppPhone } from "../../utils/whatsapp";

interface BillReceiptModalProps {
  sale: Sale | null;
  store: BusinessSummary | null;
  customerPhone?: string | null;
  onClose: () => void;
}

const PAYMENT_LABEL: Record<PaymentMethod, string> = {
  cash: "Cash",
  upi: "UPI QR",
  credit: "Credit (Udhaar)",
  card: "Card",
  bank_transfer: "Bank Transfer",
};

export function BillReceiptModal({
  sale,
  store,
  customerPhone,
  onClose,
}: BillReceiptModalProps) {
  if (!sale) return null;

  const totalTax = Number(sale.tax_amount) || 0;
  const cgst = totalTax / 2;
  const sgst = totalTax / 2;
  const discountAmt = Number(sale.discount_amount) || 0;
  const paymentLabel = PAYMENT_LABEL[sale.payment_method] ?? sale.payment_method;

  const handleShareWhatsApp = () => {
    const itemLines = sale.items.map(
      (it) =>
        `• ${it.product_name} (${formatQty(it.quantity)} ${it.unit_symbol} × ${formatINR(
          it.unit_price
        )}) = ${formatINR(it.line_total)}`
    );

    const lines = [
      `*${store?.name ?? "EasyBiz Store"}*`,
      store?.gstin ? `GSTIN: ${store.gstin}` : null,
      `Bill No: *${sale.sale_number}*`,
      `Date: ${formatDateTimeIST(sale.created_at)}`,
      `Customer: ${sale.customer_name ?? "Walk-in Customer"}`,
      "",
      "*Items:*",
      ...itemLines,
      "",
      `Subtotal: ${formatINR(sale.subtotal)}`,
      discountAmt > 0 ? `Discount: -${formatINR(discountAmt)}` : null,
      totalTax > 0
        ? `CGST: ${formatINR(cgst)} | SGST: ${formatINR(sgst)}`
        : "Tax: ₹0.00",
      `*Grand Total: ${formatINR(sale.total_amount)}*`,
      `Payment Mode: ${paymentLabel}`,
      "",
      "Thank you for shopping with us!",
    ].filter((line): line is string => line !== null);

    const waPhone = formatWhatsAppPhone(customerPhone);
    const baseUrl = waPhone ? `https://wa.me/${waPhone}` : "https://wa.me/";
    const url = `${baseUrl}?text=${encodeURIComponent(lines.join("\n"))}`;
    window.open(url, "_blank", "noopener,noreferrer");
  };

  return (
    <ModalPortal>
      <div
        className="fixed inset-0 z-[100] !m-0 flex items-center justify-center bg-slate-900/50 backdrop-blur-[2px] p-4"
        role="dialog"
        aria-modal="true"
        aria-labelledby="receipt-modal-title"
      >
        <div className="relative z-[101] max-h-[90vh] w-full max-w-md overflow-y-auto rounded-2xl bg-white p-5 shadow-2xl">
        <div className="no-print mb-3 flex items-center justify-between border-b border-slate-100 pb-3">
          <div className="flex items-center gap-2">
            <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700">
              <Receipt className="h-4 w-4" />
            </span>
            <div>
              <h3
                id="receipt-modal-title"
                className="text-base font-extrabold text-[#24123A]"
              >
                Bill Receipt
              </h3>
              <p className="text-xs text-slate-500">
                Sale recorded &amp; stock updated
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close receipt"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-[#24123A]"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Printable 80mm / 58mm Thermal Receipt Layout */}
        <div
          id="thermal-receipt-print"
          className="rounded-xl border border-dashed border-slate-300 bg-[#FFFDF7] p-4 font-mono text-xs text-slate-900"
        >
          <div className="border-b border-dashed border-slate-300 pb-2.5 text-center">
            <p className="text-sm font-extrabold uppercase tracking-wide">
              {store?.name ?? "EasyBiz Store"}
            </p>
            {store?.address && (
              <p className="mt-0.5 text-[11px] text-slate-600">{store.address}</p>
            )}
            {store?.gstin && (
              <p className="mt-0.5 text-[11px] font-semibold">
                GSTIN: {store.gstin}
              </p>
            )}
          </div>

          <div className="mt-2.5 space-y-0.5 border-b border-dashed border-slate-300 pb-2.5 text-[11px]">
            <div className="flex justify-between">
              <span>Bill #:</span>
              <span className="font-bold">{sale.sale_number}</span>
            </div>
            <div className="flex justify-between">
              <span>Date:</span>
              <span>{formatDateTimeIST(sale.created_at)}</span>
            </div>
            <div className="flex justify-between">
              <span>Customer:</span>
              <span className="truncate pl-2 font-semibold">
                {sale.customer_name ?? "Walk-in Customer"}
              </span>
            </div>
            <div className="flex justify-between">
              <span>Payment:</span>
              <span className="font-bold">{paymentLabel}</span>
            </div>
          </div>

          <div className="mt-2.5 border-b border-dashed border-slate-300 pb-2.5">
            <div className="mb-1.5 flex justify-between text-[10px] font-bold uppercase text-slate-500">
              <span>Item</span>
              <span>Amount</span>
            </div>
            <div className="space-y-1.5">
              {sale.items.map((item) => (
                <div key={item.id} className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="truncate font-semibold">{item.product_name}</p>
                    <p className="text-[10px] text-slate-600">
                      {formatQty(item.quantity)} {item.unit_symbol} ×{" "}
                      {formatINR(item.unit_price)} (GST {item.tax_rate}%)
                    </p>
                  </div>
                  <span className="shrink-0 font-bold tabular-nums">
                    {formatINR(item.line_total)}
                  </span>
                </div>
              ))}
            </div>
          </div>

          <div className="mt-2.5 space-y-1 text-[11px]">
            <div className="flex justify-between">
              <span>Subtotal</span>
              <span className="tabular-nums">{formatINR(sale.subtotal)}</span>
            </div>
            {discountAmt > 0 && (
              <div className="flex justify-between text-emerald-700">
                <span>Discount</span>
                <span className="tabular-nums">-{formatINR(discountAmt)}</span>
              </div>
            )}
            <div className="flex justify-between text-slate-600">
              <span>CGST</span>
              <span className="tabular-nums">{formatINR(cgst)}</span>
            </div>
            <div className="flex justify-between text-slate-600">
              <span>SGST</span>
              <span className="tabular-nums">{formatINR(sgst)}</span>
            </div>
            <div className="flex justify-between border-t border-dashed border-slate-300 pt-1.5 text-sm font-extrabold">
              <span>TOTAL</span>
              <span className="tabular-nums">{formatINR(sale.total_amount)}</span>
            </div>
          </div>

          <p className="mt-3 border-t border-dashed border-slate-300 pt-2 text-center text-[10px] text-slate-500">
            Thank you! Visit again · EasyBiz AI POS
          </p>
        </div>

        {/* Modal Actions */}
        <div className="no-print mt-4 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
          <button
            type="button"
            onClick={() => window.print()}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#24123A] px-4 py-2.5 text-xs font-bold text-white transition hover:bg-[#3A2159]"
          >
            <Printer className="h-4 w-4 text-[#FFD76A]" />
            Print Thermal Receipt
          </button>
          <button
            type="button"
            onClick={handleShareWhatsApp}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#1F7A5A] px-4 py-2.5 text-xs font-bold text-white transition hover:bg-[#176047]"
          >
            <MessageCircle className="h-4 w-4" />
            Share on WhatsApp
          </button>
        </div>
      </div>
    </div>
    </ModalPortal>
  );
}
