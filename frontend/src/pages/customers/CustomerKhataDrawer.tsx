import {
  ArrowDownLeft,
  ArrowUpRight,
  BookOpen,
  CheckCircle2,
  IndianRupee,
  MessageCircle,
  X,
} from "lucide-react";
import { FormEvent, useEffect, useState } from "react";

import { ModalPortal } from "../../components/common/ModalPortal";
import { extractErrorMessage, partiesApi } from "../../services/apiClient";
import { useAuthStore } from "../../stores/authStore";
import type { CustomerDetail, InvoicePaymentMethod } from "../../types/api";
import { formatDateTimeIST, formatINR } from "../../utils/format";
import { openWhatsAppPaymentReminder } from "../../utils/whatsapp";

interface CustomerKhataDrawerProps {
  customerId: string | null;
  initialDetail?: CustomerDetail | null;
  onClose: () => void;
  onUpdated?: (updated: CustomerDetail) => void;
}

const PAYMENT_OPTIONS: { id: InvoicePaymentMethod; label: string }[] = [
  { id: "cash", label: "Cash" },
  { id: "upi", label: "UPI" },
  { id: "bank_transfer", label: "Bank" },
];

export function CustomerKhataDrawer({
  customerId,
  initialDetail = null,
  onClose,
  onUpdated,
}: CustomerKhataDrawerProps) {
  const { activeBusinessId, businesses, user, isDemo } = useAuthStore();
  const activeBusiness =
    businesses.find((b) => b.id === activeBusinessId) ?? null;
  const isDemoSession =
    isDemo || user?.email.toLowerCase() === "demo@easybiz.in";
  const storeUpiId =
    activeBusiness?.upi_id || (isDemoSession ? "sharma.kirana@okaxis" : null);

  const [detail, setDetail] = useState<CustomerDetail | null>(initialDetail);
  const [loading, setLoading] = useState(!initialDetail);
  const [payAmount, setPayAmount] = useState("");
  const [payMethod, setPayMethod] = useState<InvoicePaymentMethod>("cash");
  const [payNotes, setPayNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!customerId) return;
    if (initialDetail && initialDetail.id === customerId) {
      setDetail(initialDetail);
      setLoading(false);
    } else {
      setLoading(true);
    }
    setError(null);
    setSuccessMsg(null);
    setPayAmount("");
    setPayNotes("");

    let cancelled = false;
    partiesApi
      .getCustomer(customerId)
      .then((res) => {
        if (!cancelled) {
          setDetail(res);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(extractErrorMessage(err));
          setLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [customerId, initialDetail]);

  if (!customerId) return null;

  const outstanding = Number(
    detail?.khata_summary?.outstanding_balance ?? detail?.outstanding_balance ?? 0
  );

  const handleRecordPayment = async (e: FormEvent) => {
    e.preventDefault();
    if (!detail) return;
    setError(null);
    setSuccessMsg(null);

    const amt = Number(payAmount);
    if (!Number.isFinite(amt) || amt <= 0) {
      setError("Enter a valid payment amount greater than ₹0.");
      return;
    }

    setSubmitting(true);
    try {
      const updated = await partiesApi.recordCustomerPayment(detail.id, {
        amount: amt.toFixed(2),
        payment_method: payMethod,
        notes: payNotes.trim() || undefined,
      });
      setDetail(updated);
      setPayAmount("");
      setPayNotes("");
      setSuccessMsg(
        `Payment of ${formatINR(amt)} recorded & posted to Ledger.`
      );
      onUpdated?.(updated);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ModalPortal>
      <div
        className="fixed inset-0 z-[100] !m-0 flex justify-end bg-slate-900/50 backdrop-blur-[2px]"
        role="dialog"
        aria-modal="true"
        aria-labelledby="khata-drawer-title"
      >
        <div className="relative z-[101] flex h-full w-full max-w-lg flex-col bg-[#FFFDF7] shadow-2xl">
        {/* Drawer Header */}
        <div className="flex items-start justify-between border-b border-[#24123A]/10 bg-white px-5 py-4">
          <div className="flex items-start gap-2.5">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#FFF4E0] text-[#24123A]">
              <BookOpen className="h-4 w-4" />
            </span>
            <div>
              <h3
                id="khata-drawer-title"
                className="text-base font-extrabold text-[#24123A]"
              >
                {detail?.name ?? "Customer"} — Khata Ledger
              </h3>
              <p className="text-xs text-slate-500">
                {detail?.phone ?? "No phone"}
                {detail?.email ? ` · ${detail.email}` : ""}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close Khata ledger"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-[#24123A]"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-5 overflow-y-auto p-5">
          {error && (
            <div className="rounded-xl border border-[#FF5C8A]/40 bg-[#FF5C8A]/10 px-3.5 py-2.5 text-xs font-medium text-[#9F1239]">
              {error}
            </div>
          )}

          {successMsg && (
            <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs font-semibold text-emerald-800">
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              {successMsg}
            </div>
          )}

          {loading || !detail ? (
            <div className="space-y-3">
              <div className="h-24 animate-pulse rounded-2xl bg-white" />
              <div className="h-48 animate-pulse rounded-2xl bg-white" />
            </div>
          ) : (
            <>
              {/* Summary Strip */}
              <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3">
                <div className="rounded-2xl border border-slate-200 bg-white p-3">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    Credit Given
                  </p>
                  <p className="mt-1 text-sm font-extrabold tabular-nums text-[#24123A]">
                    {formatINR(detail.khata_summary.total_credit_given)}
                  </p>
                </div>
                <div className="rounded-2xl border border-slate-200 bg-white p-3">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    Total Paid
                  </p>
                  <p className="mt-1 text-sm font-extrabold tabular-nums text-[#1F7A5A]">
                    {formatINR(detail.khata_summary.total_paid)}
                  </p>
                </div>
                <div
                  className={`col-span-2 rounded-2xl border p-3 sm:col-span-1 ${
                    outstanding > 0
                      ? "border-[#FF5C8A]/40 bg-[#FF5C8A]/10"
                      : "border-emerald-200 bg-emerald-50"
                  }`}
                >
                  <p className="text-[10px] font-bold uppercase tracking-wider text-slate-600">
                    Outstanding
                  </p>
                  <p
                    className={`mt-1 text-sm font-extrabold tabular-nums ${
                      outstanding > 0 ? "text-[#9F1239]" : "text-emerald-700"
                    }`}
                  >
                    {formatINR(outstanding)}
                  </p>
                </div>
              </div>

              {/* 1-Click WhatsApp Reminder */}
              {outstanding > 0 && (
                <button
                  type="button"
                  onClick={() =>
                    openWhatsAppPaymentReminder({
                      customerName: detail.name,
                      customerPhone: detail.phone,
                      pendingAmount: outstanding,
                      storeName: activeBusiness?.name,
                      storeUpiId,
                    })
                  }
                  className="flex w-full items-center justify-center gap-2 rounded-xl bg-[#1F7A5A] px-4 py-2.5 text-xs font-bold text-white shadow-sm transition hover:bg-[#176047]"
                >
                  <MessageCircle className="h-4 w-4" />
                  Send WhatsApp Reminder ({formatINR(outstanding)})
                </button>
              )}

              {/* Record Partial or Full Payment Form */}
              {outstanding > 0 && (
                <form
                  onSubmit={handleRecordPayment}
                  className="space-y-3 rounded-2xl border border-[#24123A]/15 bg-white p-4 shadow-sm"
                >
                  <div className="flex items-center justify-between">
                    <h4 className="flex items-center gap-1.5 text-sm font-extrabold text-[#24123A]">
                      <IndianRupee className="h-4 w-4 text-[#1F7A5A]" />
                      Record Payment
                    </h4>
                    <button
                      type="button"
                      onClick={() => setPayAmount(outstanding.toFixed(2))}
                      className="rounded-full bg-[#FFF4E0] px-2.5 py-0.5 text-[11px] font-bold text-[#24123A] hover:bg-[#FFD76A]"
                    >
                      Pay Full ({formatINR(outstanding)})
                    </button>
                  </div>

                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div>
                      <label
                        htmlFor="khata-pay-amount"
                        className="mb-1 block text-xs font-semibold text-slate-700"
                      >
                        Amount (₹) *
                      </label>
                      <input
                        id="khata-pay-amount"
                        type="number"
                        step="0.01"
                        min="0.01"
                        max={outstanding.toFixed(2)}
                        required
                        value={payAmount}
                        onChange={(e) => setPayAmount(e.target.value)}
                        placeholder={outstanding.toFixed(2)}
                        className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm font-semibold tabular-nums focus:border-[#24123A] focus:outline-none focus:ring-2 focus:ring-[#FFD76A]"
                      />
                    </div>

                    <div>
                      <span className="mb-1 block text-xs font-semibold text-slate-700">
                        Payment Mode
                      </span>
                      <div className="grid grid-cols-3 gap-1 rounded-xl bg-[#FFF4E0] p-1">
                        {PAYMENT_OPTIONS.map((opt) => (
                          <button
                            key={opt.id}
                            type="button"
                            onClick={() => setPayMethod(opt.id)}
                            className={`rounded-lg py-1.5 text-xs font-bold transition ${
                              payMethod === opt.id
                                ? "bg-[#24123A] text-white shadow-sm"
                                : "text-[#24123A]/80 hover:bg-white/70"
                            }`}
                          >
                            {opt.label}
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>

                  <div>
                    <label
                      htmlFor="khata-pay-notes"
                      className="mb-1 block text-xs font-semibold text-slate-700"
                    >
                      Optional Note
                    </label>
                    <input
                      id="khata-pay-notes"
                      type="text"
                      value={payNotes}
                      onChange={(e) => setPayNotes(e.target.value)}
                      placeholder="Part payment / GPay ref"
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-[#24123A] focus:outline-none focus:ring-2 focus:ring-[#FFD76A]"
                    />
                  </div>

                  <button
                    type="submit"
                    disabled={submitting}
                    className="w-full rounded-xl bg-[#24123A] px-4 py-2.5 text-xs font-bold text-white transition hover:bg-[#3A2159] disabled:opacity-60"
                  >
                    {submitting ? "Recording Payment..." : "Record Payment"}
                  </button>
                </form>
              )}

              {/* Chronological Khata Ledger */}
              <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                <h4 className="text-xs font-extrabold uppercase tracking-wider text-slate-500">
                  Khata Ledger History ({detail.khata_entries.length})
                </h4>

                {detail.khata_entries.length === 0 ? (
                  <p className="py-6 text-center text-xs text-slate-500">
                    No credit bills or payments recorded yet.
                  </p>
                ) : (
                  <div className="mt-3 divide-y divide-slate-100">
                    {detail.khata_entries.map((entry) => {
                      const isPayment = entry.entry_type === "payment";
                      return (
                        <div
                          key={entry.id}
                          className="flex items-start justify-between gap-3 py-2.5 text-xs"
                        >
                          <div className="flex items-start gap-2.5">
                            <span
                              className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full ${
                                isPayment
                                  ? "bg-emerald-50 text-emerald-700"
                                  : "bg-amber-50 text-amber-800"
                              }`}
                            >
                              {isPayment ? (
                                <ArrowDownLeft className="h-3.5 w-3.5" />
                              ) : (
                                <ArrowUpRight className="h-3.5 w-3.5" />
                              )}
                            </span>
                            <div>
                              <p className="font-mono font-bold text-[#24123A]">
                                {entry.reference_number}{" "}
                                <span className="font-sans text-[11px] font-medium uppercase text-slate-400">
                                  · {entry.payment_method}
                                </span>
                              </p>
                              <p className="text-[11px] text-slate-600">
                                {entry.notes ||
                                  (isPayment ? "Payment received" : "Credit sale")}
                              </p>
                              <p className="text-[10px] text-slate-400">
                                {formatDateTimeIST(entry.occurred_at)}
                              </p>
                            </div>
                          </div>
                          <span
                            className={`shrink-0 font-extrabold tabular-nums ${
                              isPayment ? "text-emerald-700" : "text-[#9F1239]"
                            }`}
                          >
                            {isPayment ? "-" : "+"}
                            {formatINR(entry.amount)}
                          </span>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
    </ModalPortal>
  );
}
