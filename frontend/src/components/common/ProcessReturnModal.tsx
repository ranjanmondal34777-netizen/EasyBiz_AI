import { AlertCircle, RotateCcw, ShieldCheck, X } from "lucide-react";
import { FormEvent, useEffect, useMemo, useState } from "react";

import { ModalPortal } from "./ModalPortal";
import {
  billingApi,
  extractErrorMessage,
  salesApi,
} from "../../services/apiClient";
import type {
  Invoice,
  ReturnReasonCategory,
  Sale,
} from "../../types/api";
import { formatINR, formatQty } from "../../utils/format";

type ReturnTarget =
  | { kind: "sale"; sale: Sale }
  | { kind: "invoice"; invoice: Invoice }
  | null;

interface ProcessReturnModalProps {
  target: ReturnTarget;
  onClose: () => void;
  onSuccess: (summaryMessage: string) => void;
}

interface ReturnLineState {
  id: string;
  productId: string | null;
  label: string;
  maxQty: number;
  unitSymbol: string;
  lineTotal: number;
  taxAmount: number;
  selected: boolean;
  returnQty: string;
}

const REASON_OPTIONS: {
  id: ReturnReasonCategory;
  label: string;
  restockNote: string;
}[] = [
  {
    id: "customer_returned",
    label: "Customer Returned (Sellable)",
    restockNote: "Restocks returned quantity back into sellable Inventory.",
  },
  {
    id: "damaged",
    label: "Damaged",
    restockNote:
      "Does NOT restock damaged items into sellable inventory.",
  },
  {
    id: "expired",
    label: "Expired",
    restockNote:
      "Does NOT restock expired items into sellable inventory.",
  },
];

export function ProcessReturnModal({
  target,
  onClose,
  onSuccess,
}: ProcessReturnModalProps) {
  const [lines, setLines] = useState<ReturnLineState[]>([]);
  const [reasonCategory, setReasonCategory] =
    useState<ReturnReasonCategory>("customer_returned");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!target) {
      setLines([]);
      return;
    }
    setError(null);
    setNotes("");
    setReasonCategory("customer_returned");

    if (target.kind === "sale") {
      setLines(
        target.sale.items.map((si, idx) => {
          const maxQty = Number(si.quantity) || 0;
          const netTaxable =
            maxQty * (Number(si.unit_price) || 0) -
            (Number(si.discount_amount) || 0);
          const taxAmt = (netTaxable * (Number(si.tax_rate) || 0)) / 100;
          return {
            id: si.id,
            productId: si.product_id,
            label: si.product_name,
            maxQty,
            unitSymbol: si.unit_symbol,
            lineTotal: Number(si.line_total) || netTaxable + taxAmt,
            taxAmount: taxAmt,
            selected: idx === 0,
            returnQty: String(Math.min(1, maxQty)),
          };
        })
      );
    } else {
      setLines(
        target.invoice.items.map((it, idx) => {
          const maxQty = Number(it.quantity) || 0;
          const taxAmt =
            (Number(it.cgst_amount) || 0) +
            (Number(it.sgst_amount) || 0) +
            (Number(it.igst_amount) || 0);
          return {
            id: it.id,
            productId: it.product_id,
            label: it.description,
            maxQty,
            unitSymbol: "units",
            lineTotal: Number(it.line_total) || 0,
            taxAmount: taxAmt,
            selected: idx === 0,
            returnQty: String(Math.min(1, maxQty)),
          };
        })
      );
    }
  }, [target]);

  const previewTotals = useMemo(() => {
    let total = 0;
    let tax = 0;
    for (const ln of lines) {
      if (!ln.selected) continue;
      const q = Math.max(0, Math.min(ln.maxQty, Number(ln.returnQty) || 0));
      if (q <= 0 || ln.maxQty <= 0) continue;
      const ratio = q / ln.maxQty;
      total += ln.lineTotal * ratio;
      tax += ln.taxAmount * ratio;
    }
    const subtotal = Math.max(0, total - tax);
    return {
      subtotal,
      cgst: tax / 2,
      sgst: tax / 2,
      total,
    };
  }, [lines]);

  if (!target) return null;

  const docNumber =
    target.kind === "sale"
      ? target.sale.sale_number
      : target.invoice.invoice_number ?? "Invoice";

  const activeReasonMeta = REASON_OPTIONS.find((r) => r.id === reasonCategory)!;

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);

    const chosen = lines
      .filter((ln) => ln.selected)
      .map((ln) => ({
        line: ln,
        qty: Number(ln.returnQty),
      }));

    if (chosen.length === 0) {
      setError("Select at least one line item to return.");
      return;
    }

    for (const { line, qty } of chosen) {
      if (!Number.isFinite(qty) || qty <= 0 || qty > line.maxQty) {
        setError(
          `Return quantity for "${line.label}" must be between 0 and ${line.maxQty}.`
        );
        return;
      }
    }

    setSubmitting(true);
    try {
      if (target.kind === "sale") {
        const res = await salesApi.processReturn(target.sale.id, {
          reason_category: reasonCategory,
          notes: notes.trim() || undefined,
          items: chosen.map(({ line, qty }) => ({
            sale_item_id: line.id,
            product_id: line.productId ?? undefined,
            quantity: qty.toFixed(3),
          })),
        });
        onSuccess(
          `Return processed (${res.credit_note.credit_note_number}, ${formatINR(
            res.credit_note.total_amount
          )}). ${
            res.restocked
              ? "Returned items restocked into Inventory."
              : "Items NOT added back to sellable stock."
          }`
        );
      } else {
        const cn = await billingApi.issueCreditNote(target.invoice.id, {
          return_reason_type: reasonCategory,
          reason:
            notes.trim() ||
            `Sales Return (${activeReasonMeta.label})`,
          items: chosen.map(({ line, qty }) => ({
            invoice_item_id: line.id,
            product_id: line.productId ?? undefined,
            quantity: qty.toFixed(3),
          })),
        });
        onSuccess(
          `Credit Note ${cn.credit_note_number} issued (${formatINR(
            cn.total_amount
          )}). ${
            cn.restocked
              ? "Returned items restocked into Inventory."
              : "Items NOT added back to sellable stock."
          }`
        );
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ModalPortal>
      <div
        className="fixed inset-0 z-[100] !m-0 flex items-center justify-center bg-slate-900/50 backdrop-blur-[2px] p-4"
        role="dialog"
        aria-modal="true"
        aria-labelledby="process-return-title"
      >
        <div className="relative z-[101] max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-2xl bg-white p-6 shadow-2xl">
        <div className="mb-4 flex items-center justify-between border-b border-slate-100 pb-3">
          <div>
            <h3
              id="process-return-title"
              className="flex items-center gap-2 text-lg font-extrabold text-[#24123A]"
            >
              <RotateCcw className="h-4 w-4 text-[#1F7A5A]" />
              Process Return · {docNumber}
            </h3>
            <p className="text-xs text-slate-500">
              Issue itemized Credit Note, reverse CGST/SGST &amp; update ledger
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close return modal"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-[#24123A]"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {error && (
          <div className="mb-4 flex items-start gap-2 rounded-xl border border-[#FF5C8A]/40 bg-[#FF5C8A]/10 px-3.5 py-2.5 text-xs font-medium text-[#9F1239]">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {/* Select Line Items & Quantities */}
          <div>
            <p className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-500">
              Select Items &amp; Return Quantities
            </p>
            <div className="space-y-2">
              {lines.map((ln) => (
                <div
                  key={ln.id}
                  className={`flex items-center justify-between gap-3 rounded-xl border p-3 text-sm ${
                    ln.selected
                      ? "border-[#24123A]/30 bg-[#FFFDF7]"
                      : "border-slate-200 bg-white opacity-75"
                  }`}
                >
                  <label className="flex min-w-0 flex-1 cursor-pointer items-center gap-2.5">
                    <input
                      type="checkbox"
                      checked={ln.selected}
                      onChange={(e) =>
                        setLines((prev) =>
                          prev.map((x) =>
                            x.id === ln.id
                              ? { ...x, selected: e.target.checked }
                              : x
                          )
                        )
                      }
                      className="h-4 w-4 rounded border-slate-300 accent-[#24123A]"
                    />
                    <div className="min-w-0">
                      <p className="truncate font-semibold text-[#24123A]">
                        {ln.label}
                      </p>
                      <p className="text-xs text-slate-500">
                        Billed: {formatQty(ln.maxQty)} {ln.unitSymbol} ·{" "}
                        {formatINR(ln.lineTotal)}
                      </p>
                    </div>
                  </label>
                  <div className="w-28 shrink-0">
                    <label className="block text-[10px] font-semibold uppercase text-slate-400">
                      Return Qty
                    </label>
                    <input
                      type="number"
                      step="0.001"
                      min="0.001"
                      max={ln.maxQty}
                      disabled={!ln.selected}
                      value={ln.returnQty}
                      onChange={(e) =>
                        setLines((prev) =>
                          prev.map((x) =>
                            x.id === ln.id
                              ? { ...x, returnQty: e.target.value }
                              : x
                          )
                        )
                      }
                      className="mt-0.5 w-full rounded-lg border border-slate-300 px-2.5 py-1 text-right text-sm font-semibold tabular-nums disabled:bg-slate-100"
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Return Reason */}
          <div>
            <label
              htmlFor="return-reason-category"
              className="mb-1.5 block text-xs font-bold uppercase tracking-wider text-slate-500"
            >
              Return Reason
            </label>
            <select
              id="return-reason-category"
              value={reasonCategory}
              onChange={(e) =>
                setReasonCategory(e.target.value as ReturnReasonCategory)
              }
              className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm font-semibold text-[#24123A] focus:border-[#24123A] focus:outline-none focus:ring-2 focus:ring-[#FFD76A]"
            >
              {REASON_OPTIONS.map((opt) => (
                <option key={opt.id} value={opt.id}>
                  {opt.label}
                </option>
              ))}
            </select>
            <p
              className={`mt-1.5 flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold ${
                reasonCategory === "customer_returned"
                  ? "bg-emerald-50 text-emerald-800"
                  : "bg-amber-50 text-amber-900"
              }`}
            >
              <ShieldCheck className="h-3.5 w-3.5 shrink-0" />
              {activeReasonMeta.restockNote}
            </p>
          </div>

          <div>
            <label
              htmlFor="return-notes"
              className="mb-1 block text-xs font-semibold text-slate-700"
            >
              Optional Notes
            </label>
            <input
              id="return-notes"
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="e.g. Torn packet / customer switched brand"
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm"
            />
          </div>

          {/* Live Credit Note Reversal Summary */}
          <div className="space-y-1 rounded-2xl bg-[#FFF4E0]/70 p-4 text-xs">
            <div className="flex justify-between text-slate-600">
              <span>Taxable Return Subtotal</span>
              <span className="font-semibold tabular-nums">
                {formatINR(previewTotals.subtotal)}
              </span>
            </div>
            <div className="flex justify-between text-slate-600">
              <span>Reversed CGST + SGST</span>
              <span className="font-semibold tabular-nums">
                {formatINR(previewTotals.cgst)} + {formatINR(previewTotals.sgst)}
              </span>
            </div>
            <div className="flex justify-between border-t border-[#24123A]/15 pt-1.5 text-sm font-extrabold text-[#24123A]">
              <span>Credit Note Total</span>
              <span className="tabular-nums">
                {formatINR(previewTotals.total)}
              </span>
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting || previewTotals.total <= 0}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#24123A] px-5 py-2 text-sm font-bold text-white hover:bg-[#3A2159] disabled:opacity-50"
            >
              <RotateCcw className="h-4 w-4 text-[#FFD76A]" />
              {submitting ? "Processing..." : "Process Return"}
            </button>
          </div>
        </form>
      </div>
    </div>
    </ModalPortal>
  );
}
