import {
  CheckCircle2,
  CreditCard,
  FileDown,
  FileText,
  Plus,
  Receipt,
  RotateCcw,
  Trash2,
  X,
} from "lucide-react";
import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";

import { ModalPortal } from "../../components/common/ModalPortal";
import { ProcessReturnModal } from "../../components/common/ProcessReturnModal";

import {
  billingApi,
  extractErrorMessage,
  inventoryApi,
  partiesApi,
} from "../../services/apiClient";
import { useAuthStore } from "../../stores/authStore";
import {
  getTabCache,
  useDashboardCacheStore,
} from "../../stores/dashboardCacheStore";
import type {
  Customer,
  Invoice,
  InvoicePaymentMethod,
  InvoiceStatus,
  PricingMode,
  Product,
} from "../../types/api";
import { formatINR } from "../../utils/format";

const GST_SLABS = ["0.00", "5.00", "12.00", "18.00", "28.00"];

const STATUS_BADGE: Record<InvoiceStatus, string> = {
  draft: "bg-slate-100 text-slate-700",
  issued: "bg-blue-50 text-blue-700",
  partially_paid: "bg-amber-50 text-amber-700",
  paid: "bg-emerald-50 text-emerald-700",
  cancelled: "bg-red-50 text-red-700",
};

interface DraftLine {
  product_id: string;
  description: string;
  hsn_sac: string;
  quantity: string;
  unit_price: string;
  discount_amount: string;
  tax_rate: string;
}

export function BillingPage() {
  const { activeBusinessId, businesses } = useAuthStore();
  const setTabCache = useDashboardCacheStore((s) => s.setTabCache);
  const initialCache = getTabCache(activeBusinessId, "billing");

  const activeBusiness = businesses.find((b) => b.id === activeBusinessId);
  const businessStateCode =
    activeBusiness?.gstin && activeBusiness.gstin.length >= 2
      ? activeBusiness.gstin.slice(0, 2)
      : "27";

  const [invoices, setInvoices] = useState<Invoice[]>(
    initialCache?.invoices ?? []
  );
  const [customers, setCustomers] = useState<Customer[]>(
    initialCache?.customers ?? []
  );
  const [products, setProducts] = useState<Product[]>(
    initialCache?.products ?? []
  );
  const [loading, setLoading] = useState(!initialCache);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Create Invoice modal
  const [showCreate, setShowCreate] = useState(false);
  const [customerId, setCustomerId] = useState("");
  const [placeOfSupply, setPlaceOfSupply] = useState(businessStateCode);
  const [pricingMode, setPricingMode] = useState<PricingMode>("tax_exclusive");
  const [dueDate, setDueDate] = useState("");
  const [notes, setNotes] = useState("");
  const [lines, setLines] = useState<DraftLine[]>([
    {
      product_id: "",
      description: "",
      hsn_sac: "",
      quantity: "1",
      unit_price: "",
      discount_amount: "0.00",
      tax_rate: "18.00",
    },
  ]);
  const [creating, setCreating] = useState(false);

  // Record Payment modal
  const [paymentInvoice, setPaymentInvoice] = useState<Invoice | null>(null);
  const [payAmount, setPayAmount] = useState("");
  const [payMethod, setPayMethod] = useState<InvoicePaymentMethod>("upi");
  const [payRef, setPayRef] = useState("");
  const [recordingPay, setRecordingPay] = useState(false);

  // Issue Credit Note modal
  const [cnInvoice, setCnInvoice] = useState<Invoice | null>(null);
  const [cnAmount, setCnAmount] = useState("");
  const [cnReason, setCnReason] = useState("");
  const [issuingCn, setIssuingCn] = useState(false);

  // Itemized Process Return modal
  const [returnInvoice, setReturnInvoice] = useState<Invoice | null>(null);

  const loadData = useCallback(async () => {
    if (!activeBusinessId) return;
    const cached = getTabCache(activeBusinessId, "billing");
    if (cached) {
      setInvoices(cached.invoices);
      setCustomers(cached.customers);
      setProducts(cached.products);
      setLoading(false);
    } else {
      setLoading(true);
    }
    setError(null);
    try {
      const [invList, custList, prodList] = await Promise.all([
        billingApi.listInvoices(),
        partiesApi.listCustomers(),
        inventoryApi.listProducts(),
      ]);
      setInvoices(invList);
      setCustomers(custList);
      setProducts(prodList);
      setTabCache(activeBusinessId, "billing", {
        invoices: invList,
        customers: custList,
        products: prodList,
      });
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [activeBusinessId, setTabCache]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useEffect(() => {
    setPlaceOfSupply(businessStateCode);
  }, [businessStateCode]);

  const isIntraState = useMemo(() => {
    if (!activeBusiness?.gstin) return true;
    return businessStateCode === placeOfSupply.trim().toUpperCase();
  }, [activeBusiness?.gstin, businessStateCode, placeOfSupply]);

  // Live preview of GST totals in INR cents
  const preview = useMemo(() => {
    let taxableCents = 0;
    let taxCents = 0;

    for (const l of lines) {
      const qty = Math.max(0, Number(l.quantity) || 0);
      const rateCents = Math.round((Number(l.unit_price) || 0) * 100);
      const grossCents = Math.round(qty * rateCents);
      const discCents = Math.round((Number(l.discount_amount) || 0) * 100);
      const netCents = Math.max(0, grossCents - discCents);
      const taxRate = Number(l.tax_rate) || 0;

      if (pricingMode === "tax_inclusive") {
        const lineTaxable = Math.round(netCents / (1 + taxRate / 100));
        taxableCents += lineTaxable;
        taxCents += netCents - lineTaxable;
      } else {
        const lineTax = Math.round((netCents * taxRate) / 100);
        taxableCents += netCents;
        taxCents += lineTax;
      }
    }

    const cgstCents = isIntraState ? Math.round(taxCents / 2) : 0;
    const sgstCents = isIntraState ? taxCents - cgstCents : 0;
    const igstCents = isIntraState ? 0 : taxCents;

    return {
      taxable: taxableCents / 100,
      cgst: cgstCents / 100,
      sgst: sgstCents / 100,
      igst: igstCents / 100,
      grandTotal: (taxableCents + taxCents) / 100,
    };
  }, [lines, pricingMode, isIntraState]);

  const handleProductPick = (idx: number, productId: string) => {
    const prod = products.find((p) => p.id === productId);
    setLines((prev) =>
      prev.map((l, i) => {
        if (i !== idx) return l;
        if (!prod) return { ...l, product_id: "" };
        return {
          ...l,
          product_id: prod.id,
          description: prod.name,
          hsn_sac: prod.hsn_sac ?? "",
          unit_price: prod.selling_price,
          tax_rate: prod.tax_rate,
        };
      })
    );
  };

  const handleCreateInvoice = async (e: FormEvent) => {
    e.preventDefault();
    setCreating(true);
    setError(null);
    setSuccessMsg(null);
    try {
      await billingApi.createInvoice({
        customer_id: customerId || null,
        place_of_supply_state: placeOfSupply,
        pricing_mode: pricingMode,
        due_date: dueDate || undefined,
        notes: notes.trim() || undefined,
        items: lines.map((l) => ({
          product_id: l.product_id || null,
          description: l.description,
          hsn_sac: l.hsn_sac.trim() || undefined,
          quantity: l.quantity,
          unit_price: l.unit_price,
          discount_amount: l.discount_amount || "0.00",
          tax_rate: l.tax_rate,
        })),
      });
      setShowCreate(false);
      setSuccessMsg("Draft tax invoice created.");
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setCreating(false);
    }
  };

  const handleFinalize = async (inv: Invoice) => {
    setError(null);
    setSuccessMsg(null);
    try {
      const finalized = await billingApi.finalizeInvoice(inv.id);
      setSuccessMsg(
        `Invoice ${finalized.invoice_number} finalized and posted to ledger.`
      );
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleDownloadPdf = async (inv: Invoice) => {
    setError(null);
    try {
      await billingApi.downloadInvoicePdf(
        inv.id,
        `${inv.invoice_number ?? "draft-invoice"}.pdf`
      );
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleRecordPayment = async (e: FormEvent) => {
    e.preventDefault();
    if (!paymentInvoice) return;
    setRecordingPay(true);
    setError(null);
    try {
      await billingApi.recordPayment({
        invoice_id: paymentInvoice.id,
        amount: payAmount,
        method: payMethod,
        reference_number: payRef.trim() || undefined,
      });
      setPaymentInvoice(null);
      setPayAmount("");
      setPayRef("");
      setSuccessMsg("Payment recorded and posted to ledger.");
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setRecordingPay(false);
    }
  };

  const handleIssueCreditNote = async (e: FormEvent) => {
    e.preventDefault();
    if (!cnInvoice) return;
    setIssuingCn(true);
    setError(null);
    try {
      const cn = await billingApi.issueCreditNote(cnInvoice.id, {
        reason: cnReason,
        amount: cnAmount.trim() || undefined,
      });
      setCnInvoice(null);
      setCnAmount("");
      setCnReason("");
      setSuccessMsg(`Credit note ${cn.credit_note_number} issued.`);
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setIssuingCn(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold text-slate-900 sm:text-2xl">
            GST Billing & Invoices
          </h2>
          <p className="text-sm text-slate-500">
            CGST/SGST & IGST tax invoices, PDF exports, payments, and credit notes
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowCreate(true)}
          className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-brand-600 px-3.5 py-2 text-sm font-semibold text-white hover:bg-brand-700 sm:w-auto"
        >
          <Plus className="h-4 w-4" />
          Create Tax Invoice
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}
      {successMsg && (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-medium text-emerald-800">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          {successMsg}
        </div>
      )}

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">
            Loading invoices...
          </div>
        ) : invoices.length === 0 ? (
          <div className="p-10 text-center">
            <FileText className="mx-auto h-10 w-10 text-slate-300" />
            <p className="mt-2 text-sm font-medium text-slate-700">
              No invoices created yet
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Invoice #</th>
                  <th className="px-4 py-3">Customer</th>
                  <th className="px-4 py-3">GST Split</th>
                  <th className="px-4 py-3 text-right">Grand Total</th>
                  <th className="px-4 py-3 text-right">Balance Due</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {invoices.map((inv) => (
                  <tr key={inv.id} className="hover:bg-slate-50/60">
                    <td className="px-4 py-3">
                      <p className="font-mono text-xs font-semibold text-slate-900">
                        {inv.invoice_number ?? "DRAFT"}
                      </p>
                      <p className="text-[11px] text-slate-400">
                        {inv.invoice_date} · POS {inv.place_of_supply_state}
                      </p>
                    </td>
                    <td className="px-4 py-3 text-slate-700">
                      {inv.customer_name ?? "Walk-in"}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      {Number(inv.igst_total) > 0
                        ? `IGST: ${formatINR(inv.igst_total)}`
                        : `CGST ${formatINR(inv.cgst_total)} + SGST ${formatINR(inv.sgst_total)}`}
                    </td>
                    <td className="px-4 py-3 text-right font-semibold text-slate-900">
                      {formatINR(inv.grand_total)}
                    </td>
                    <td className="px-4 py-3 text-right font-medium text-slate-700">
                      {formatINR(inv.balance_due)}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ${
                          STATUS_BADGE[inv.status]
                        }`}
                      >
                        {inv.status.replace("_", " ")}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex flex-wrap justify-end gap-1.5">
                        {inv.status === "draft" && (
                          <button
                            type="button"
                            onClick={() => handleFinalize(inv)}
                            className="rounded bg-brand-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-brand-700"
                          >
                            Finalize & Post
                          </button>
                        )}
                        {(inv.status === "issued" ||
                          inv.status === "partially_paid") && (
                          <button
                            type="button"
                            onClick={() => {
                              setPaymentInvoice(inv);
                              setPayAmount(inv.balance_due);
                            }}
                            className="inline-flex items-center gap-1 rounded border border-emerald-300 bg-emerald-50 px-2 py-1 text-xs font-medium text-emerald-700 hover:bg-emerald-100"
                          >
                            <CreditCard className="h-3 w-3" />
                            Pay
                          </button>
                        )}
                        {inv.status !== "draft" && inv.status !== "cancelled" && (
                          <>
                            <button
                              type="button"
                              onClick={() => setReturnInvoice(inv)}
                              className="inline-flex items-center gap-1 rounded border border-[#24123A]/20 bg-[#FFF4E0]/70 px-2 py-1 text-xs font-semibold text-[#24123A] hover:bg-[#FFD76A]/60"
                            >
                              <RotateCcw className="h-3 w-3" />
                              Process Return
                            </button>
                            <button
                              type="button"
                              onClick={() => {
                                setCnInvoice(inv);
                                setCnAmount("");
                                setCnReason("");
                              }}
                              className="inline-flex items-center gap-1 rounded border border-slate-200 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                            >
                              <Receipt className="h-3 w-3" />
                              Credit Note
                            </button>
                          </>
                        )}
                        <button
                          type="button"
                          onClick={() => handleDownloadPdf(inv)}
                          className="inline-flex items-center gap-1 rounded border border-slate-200 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                        >
                          <FileDown className="h-3 w-3" />
                          PDF
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Create Tax Invoice Modal */}
      {showCreate && (
        <ModalPortal>
          <div className="fixed inset-0 z-[100] !m-0 flex items-center justify-center bg-slate-900/50 backdrop-blur-[2px] p-4">
            <div className="relative z-[101] max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between border-b border-slate-200 pb-3">
              <div>
                <h3 className="text-lg font-bold text-slate-900">
                  Create Tax Invoice (Draft)
                </h3>
                <p className="text-xs text-slate-500">
                  {isIntraState
                    ? `Intra-state (${businessStateCode} == ${placeOfSupply}): splits tax 50/50 into CGST + SGST`
                    : `Inter-state (${businessStateCode} != ${placeOfSupply}): applies 100% IGST`}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setShowCreate(false)}
                className="rounded p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleCreateInvoice} className="space-y-4">
              <div className="grid gap-3 sm:grid-cols-4">
                <div className="sm:col-span-2">
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Customer
                  </label>
                  <select
                    value={customerId}
                    onChange={(e) => setCustomerId(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="">Walk-in Customer</option>
                    {customers.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name} {c.gstin ? `(${c.gstin})` : ""}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Place of Supply State Code
                  </label>
                  <input
                    type="text"
                    required
                    maxLength={8}
                    value={placeOfSupply}
                    onChange={(e) => setPlaceOfSupply(e.target.value.toUpperCase())}
                    placeholder="24"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm uppercase"
                  />
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Pricing Mode
                  </label>
                  <select
                    value={pricingMode}
                    onChange={(e) =>
                      setPricingMode(e.target.value as PricingMode)
                    }
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="tax_exclusive">Tax Exclusive</option>
                    <option value="tax_inclusive">Tax Inclusive</option>
                  </select>
                </div>
              </div>

              <div className="space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Line Items
                  </span>
                  <button
                    type="button"
                    onClick={() =>
                      setLines((prev) => [
                        ...prev,
                        {
                          product_id: "",
                          description: "",
                          hsn_sac: "",
                          quantity: "1",
                          unit_price: "",
                          discount_amount: "0.00",
                          tax_rate: "18.00",
                        },
                      ])
                    }
                    className="text-xs font-semibold text-brand-600 hover:underline"
                  >
                    + Add Line
                  </button>
                </div>

                {lines.map((line, idx) => (
                  <div
                    key={idx}
                    className="grid grid-cols-2 gap-2 rounded-lg border border-slate-200 p-3 sm:grid-cols-12"
                  >
                    <div className="col-span-2 sm:col-span-3">
                      <label className="block text-[11px] text-slate-500">
                        Product (optional)
                      </label>
                      <select
                        value={line.product_id}
                        onChange={(e) => handleProductPick(idx, e.target.value)}
                        className="w-full rounded border border-slate-300 bg-white px-2 py-1.5 text-xs"
                      >
                        <option value="">Custom item</option>
                        {products.map((p) => (
                          <option key={p.id} value={p.id}>
                            {p.name}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="col-span-2 sm:col-span-3">
                      <label className="block text-[11px] text-slate-500">
                        Description *
                      </label>
                      <input
                        type="text"
                        required
                        value={line.description}
                        onChange={(e) =>
                          setLines((prev) =>
                            prev.map((x, i) =>
                              i === idx ? { ...x, description: e.target.value } : x
                            )
                          )
                        }
                        className="w-full rounded border border-slate-300 px-2 py-1.5 text-xs"
                      />
                    </div>
                    <div className="col-span-1 sm:col-span-1">
                      <label className="block text-[11px] text-slate-500">
                        HSN
                      </label>
                      <input
                        type="text"
                        value={line.hsn_sac}
                        onChange={(e) =>
                          setLines((prev) =>
                            prev.map((x, i) =>
                              i === idx ? { ...x, hsn_sac: e.target.value } : x
                            )
                          )
                        }
                        className="w-full rounded border border-slate-300 px-2 py-1.5 text-xs"
                      />
                    </div>
                    <div className="col-span-1 sm:col-span-1">
                      <label className="block text-[11px] text-slate-500">
                        Qty
                      </label>
                      <input
                        type="number"
                        step="0.001"
                        min="0.001"
                        required
                        value={line.quantity}
                        onChange={(e) =>
                          setLines((prev) =>
                            prev.map((x, i) =>
                              i === idx ? { ...x, quantity: e.target.value } : x
                            )
                          )
                        }
                        className="w-full rounded border border-slate-300 px-2 py-1.5 text-xs"
                      />
                    </div>
                    <div className="col-span-1 sm:col-span-2">
                      <label className="block text-[11px] text-slate-500">
                        Rate (₹) *
                      </label>
                      <input
                        type="number"
                        step="0.01"
                        min="0"
                        required
                        value={line.unit_price}
                        onChange={(e) =>
                          setLines((prev) =>
                            prev.map((x, i) =>
                              i === idx ? { ...x, unit_price: e.target.value } : x
                            )
                          )
                        }
                        className="w-full rounded border border-slate-300 px-2 py-1.5 text-xs"
                      />
                    </div>
                    <div className="col-span-1 flex items-end gap-1 sm:col-span-2">
                      <div className="flex-1">
                        <label className="block text-[11px] text-slate-500">
                          GST %
                        </label>
                        <select
                          value={line.tax_rate}
                          onChange={(e) =>
                            setLines((prev) =>
                              prev.map((x, i) =>
                                i === idx ? { ...x, tax_rate: e.target.value } : x
                              )
                            )
                          }
                          className="w-full rounded border border-slate-300 bg-white px-1.5 py-1.5 text-xs"
                        >
                          {GST_SLABS.map((slab) => (
                            <option key={slab} value={slab}>
                              {slab}%
                            </option>
                          ))}
                        </select>
                      </div>
                      {lines.length > 1 && (
                        <button
                          type="button"
                          onClick={() =>
                            setLines((prev) => prev.filter((_, i) => i !== idx))
                          }
                          className="pb-1.5 text-slate-400 hover:text-red-600"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Due Date (optional)
                  </label>
                  <input
                    type="date"
                    value={dueDate}
                    onChange={(e) => setDueDate(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Notes (optional)
                  </label>
                  <input
                    type="text"
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div className="rounded-lg bg-slate-50 p-3.5 text-sm">
                <div className="flex justify-between text-slate-600">
                  <span>Taxable Subtotal</span>
                  <span>{formatINR(preview.taxable)}</span>
                </div>
                {isIntraState ? (
                  <>
                    <div className="flex justify-between text-slate-600">
                      <span>CGST</span>
                      <span>{formatINR(preview.cgst)}</span>
                    </div>
                    <div className="flex justify-between text-slate-600">
                      <span>SGST</span>
                      <span>{formatINR(preview.sgst)}</span>
                    </div>
                  </>
                ) : (
                  <div className="flex justify-between text-slate-600">
                    <span>IGST</span>
                    <span>{formatINR(preview.igst)}</span>
                  </div>
                )}
                <div className="mt-1 flex justify-between border-t border-slate-200 pt-1.5 font-bold text-slate-900">
                  <span>Estimated Grand Total</span>
                  <span>{formatINR(preview.grandTotal)}</span>
                </div>
              </div>

              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowCreate(false)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creating}
                  className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
                >
                  {creating ? "Creating..." : "Create Draft Invoice"}
                </button>
              </div>
            </form>
          </div>
        </div>
        </ModalPortal>
      )}

      {/* Record Payment Modal */}
      {paymentInvoice && (
        <ModalPortal>
          <div className="fixed inset-0 z-[100] !m-0 flex items-center justify-center bg-slate-900/50 backdrop-blur-[2px] p-4">
            <div className="relative z-[101] max-h-[90vh] w-full max-w-md overflow-y-auto rounded-xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-lg font-bold text-slate-900">
                Record Payment · {paymentInvoice.invoice_number}
              </h3>
              <button
                type="button"
                onClick={() => setPaymentInvoice(null)}
                className="rounded p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleRecordPayment} className="space-y-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Amount (₹) — Balance: {formatINR(paymentInvoice.balance_due)}
                </label>
                <input
                  type="number"
                  step="0.01"
                  min="0.01"
                  max={paymentInvoice.balance_due}
                  required
                  value={payAmount}
                  onChange={(e) => setPayAmount(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Method
                </label>
                <select
                  value={payMethod}
                  onChange={(e) =>
                    setPayMethod(e.target.value as InvoicePaymentMethod)
                  }
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="upi">UPI</option>
                  <option value="bank_transfer">Bank Transfer</option>
                  <option value="cash">Cash</option>
                  <option value="card">Card</option>
                  <option value="cheque">Cheque</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Reference # (optional)
                </label>
                <input
                  type="text"
                  value={payRef}
                  onChange={(e) => setPayRef(e.target.value)}
                  placeholder="UTR / UPI Ref"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setPaymentInvoice(null)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={recordingPay}
                  className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700"
                >
                  {recordingPay ? "Saving..." : "Record Payment"}
                </button>
              </div>
            </form>
          </div>
        </div>
        </ModalPortal>
      )}

      {/* Issue Credit Note Modal */}
      {cnInvoice && (
        <ModalPortal>
          <div className="fixed inset-0 z-[100] !m-0 flex items-center justify-center bg-slate-900/50 backdrop-blur-[2px] p-4">
            <div className="relative z-[101] max-h-[90vh] w-full max-w-md overflow-y-auto rounded-xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-lg font-bold text-slate-900">
                Issue Credit Note · {cnInvoice.invoice_number}
              </h3>
              <button
                type="button"
                onClick={() => setCnInvoice(null)}
                className="rounded p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleIssueCreditNote} className="space-y-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Credit Amount (₹) — leave blank for remaining balance
                </label>
                <input
                  type="number"
                  step="0.01"
                  min="0.01"
                  value={cnAmount}
                  onChange={(e) => setCnAmount(e.target.value)}
                  placeholder={cnInvoice.grand_total}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Reason *
                </label>
                <textarea
                  rows={2}
                  required
                  minLength={2}
                  value={cnReason}
                  onChange={(e) => setCnReason(e.target.value)}
                  placeholder="Returned goods or rate correction"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setCnInvoice(null)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={issuingCn}
                  className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white"
                >
                  {issuingCn ? "Issuing..." : "Issue Credit Note"}
                </button>
              </div>
            </form>
          </div>
        </div>
        </ModalPortal>
      )}
      <ProcessReturnModal
        target={
          returnInvoice ? { kind: "invoice", invoice: returnInvoice } : null
        }
        onClose={() => setReturnInvoice(null)}
        onSuccess={async (msg) => {
          setReturnInvoice(null);
          setSuccessMsg(msg);
          await loadData();
        }}
      />
    </div>
  );
}
