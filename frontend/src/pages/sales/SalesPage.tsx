import {
  CheckCircle2,
  Plus,
  QrCode,
  Receipt,
  RotateCcw,
  Search,
  ShoppingCart,
  Trash2,
  X,
} from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import {
  FormEvent,
  KeyboardEvent,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import {
  extractErrorMessage,
  inventoryApi,
  partiesApi,
  salesApi,
} from "../../services/apiClient";
import { useAuthStore } from "../../stores/authStore";
import {
  getTabCache,
  useDashboardCacheStore,
} from "../../stores/dashboardCacheStore";
import type {
  Customer,
  PaymentMethod,
  Product,
  Sale,
} from "../../types/api";
import { formatDateTimeIST, formatINR, formatQty } from "../../utils/format";
import { ModalPortal } from "../../components/common/ModalPortal";
import { ProcessReturnModal } from "../../components/common/ProcessReturnModal";
import { BillReceiptModal } from "./BillReceiptModal";

interface CartLine {
  product: Product;
  quantity: string;
  discount_amount: string;
}

const POS_PAYMENT_MODES: { id: PaymentMethod; label: string }[] = [
  { id: "cash", label: "Cash" },
  { id: "upi", label: "UPI QR" },
  { id: "credit", label: "Credit (Udhaar)" },
];

export function SalesPage() {
  const { activeBusinessId, businesses, user, isDemo } = useAuthStore();
  const activeBusiness =
    businesses.find((b) => b.id === activeBusinessId) ?? null;
  const isDemoSession =
    isDemo || user?.email.toLowerCase() === "demo@easybiz.in";
  const isCashier = activeBusiness?.role === "cashier";
  const setTabCache = useDashboardCacheStore((s) => s.setTabCache);
  const initialCache = getTabCache(activeBusinessId, "sales");
  const initialCatalog = inventoryApi.getCachedProducts();

  const [tab, setTab] = useState<"pos" | "history">("pos");
  const [products, setProducts] = useState<Product[]>(
    initialCache?.products ?? initialCatalog ?? []
  );
  const [customers, setCustomers] = useState<Customer[]>(
    initialCache?.customers ?? []
  );
  const [sales, setSales] = useState<Sale[]>(initialCache?.sales ?? []);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(
    !(initialCache || (initialCatalog && initialCatalog.length > 0))
  );
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // POS cart state
  const [cart, setCart] = useState<CartLine[]>([]);
  const [customerId, setCustomerId] = useState("");
  const [paymentMethod, setPaymentMethod] = useState<PaymentMethod>("cash");
  const [orderDiscount, setOrderDiscount] = useState("0.00");
  const [notes, setNotes] = useState("");
  const [submittingSale, setSubmittingSale] = useState(false);

  // Post-Sale Receipt modal
  const [receiptSale, setReceiptSale] = useState<{
    sale: Sale;
    customerPhone: string | null;
  } | null>(null);

  // Itemized Process Return modal
  const [returnSale, setReturnSale] = useState<Sale | null>(null);

  // Detail / Refund modal
  const [selectedSale, setSelectedSale] = useState<Sale | null>(null);
  const [refundReason, setRefundReason] = useState("");
  const [refunding, setRefunding] = useState(false);

  const searchInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const handleGlobalKeyDown = (e: globalThis.KeyboardEvent) => {
      if (tab !== "pos" || selectedSale || receiptSale) return;
      if (e.key === "F2") {
        e.preventDefault();
        searchInputRef.current?.focus();
        searchInputRef.current?.select();
        return;
      }
      if (e.key === "/") {
        const target = e.target as HTMLElement | null;
        const tag = target?.tagName;
        if (
          tag === "INPUT" ||
          tag === "TEXTAREA" ||
          tag === "SELECT" ||
          target?.isContentEditable
        ) {
          return;
        }
        e.preventDefault();
        searchInputRef.current?.focus();
        searchInputRef.current?.select();
      }
    };
    window.addEventListener("keydown", handleGlobalKeyDown);
    return () => window.removeEventListener("keydown", handleGlobalKeyDown);
  }, [tab, selectedSale, receiptSale]);

  const loadData = useCallback(async () => {
    if (!activeBusinessId) return;
    const cachedTab = getTabCache(activeBusinessId, "sales");
    const cachedCatalog = inventoryApi.getCachedProducts();
    if (cachedTab) {
      setProducts(cachedTab.products);
      setCustomers(cachedTab.customers);
      setSales(cachedTab.sales);
      setLoading(false);
    } else if (cachedCatalog && cachedCatalog.length > 0) {
      setProducts(cachedCatalog);
      setLoading(false);
    } else {
      setLoading(true);
    }
    setError(null);
    try {
      const [prods, custs, saleList] = await Promise.all([
        inventoryApi.listProducts(),
        partiesApi.listCustomers(),
        salesApi.list(50),
      ]);
      setProducts(prods);
      setCustomers(custs);
      setSales(saleList);
      setTabCache(activeBusinessId, "sales", {
        products: prods,
        customers: custs,
        sales: saleList,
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

  const filteredProducts = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return products;
    return products.filter(
      (p) =>
        p.name.toLowerCase().includes(q) ||
        p.sku.toLowerCase().includes(q) ||
        (p.barcode && p.barcode.toLowerCase().includes(q))
    );
  }, [products, search]);

  const addToCart = (product: Product) => {
    setSuccessMsg(null);
    setError(null);
    setCart((prev) => {
      const idx = prev.findIndex((c) => c.product.id === product.id);
      if (idx >= 0) {
        const next = [...prev];
        const currentQty = Number(next[idx].quantity) || 0;
        next[idx] = { ...next[idx], quantity: String(currentQty + 1) };
        return next;
      }
      return [...prev, { product, quantity: "1", discount_amount: "0.00" }];
    });
  };

  const updateCartLine = (
    productId: string,
    patch: Partial<Pick<CartLine, "quantity" | "discount_amount">>
  ) => {
    setCart((prev) =>
      prev.map((c) => (c.product.id === productId ? { ...c, ...patch } : c))
    );
  };

  const removeCartLine = (productId: string) => {
    setCart((prev) => prev.filter((c) => c.product.id !== productId));
  };

  // Deterministic preview calculation (authoritative calculation happens on backend)
  const totals = useMemo(() => {
    let subtotalCents = 0;
    let itemDiscountCents = 0;
    let taxCents = 0;

    for (const line of cart) {
      const qty = Math.max(0, Number(line.quantity) || 0);
      const priceCents = Math.round(Number(line.product.selling_price) * 100);
      const grossCents = Math.round(qty * priceCents);
      const discCents = Math.round(
        Math.max(0, Number(line.discount_amount) || 0) * 100
      );
      const taxableCents = Math.max(0, grossCents - discCents);
      const taxRate = Number(line.product.tax_rate) || 0;
      const lineTaxCents = Math.round((taxableCents * taxRate) / 100);

      subtotalCents += grossCents;
      itemDiscountCents += discCents;
      taxCents += lineTaxCents;
    }

    const orderDiscCents = Math.round(
      Math.max(0, Number(orderDiscount) || 0) * 100
    );
    const totalDiscountCents = itemDiscountCents + orderDiscCents;
    const totalCents = Math.max(0, subtotalCents - totalDiscountCents + taxCents);

    return {
      subtotal: subtotalCents / 100,
      discount: totalDiscountCents / 100,
      tax: taxCents / 100,
      total: totalCents / 100,
    };
  }, [cart, orderDiscount]);

  const storeUpiId =
    activeBusiness?.upi_id || (isDemoSession ? "sharma.kirana@okaxis" : "");
  const upiUri =
    paymentMethod === "upi" && totals.total > 0 && storeUpiId
      ? `upi://pay?pa=${encodeURIComponent(storeUpiId)}&pn=${encodeURIComponent(
          activeBusiness?.name ?? "EasyBiz Store"
        )}&am=${totals.total.toFixed(2)}&cu=INR`
      : "";

  const handleSearchKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key !== "Enter") return;
    e.preventDefault();
    const q = search.trim().toLowerCase();
    if (!q) return;

    const exactMatch = products.find(
      (p) =>
        p.sku.toLowerCase() === q ||
        (p.barcode && p.barcode.toLowerCase() === q)
    );
    const candidate =
      exactMatch ?? (filteredProducts.length === 1 ? filteredProducts[0] : null);
    if (!candidate) return;

    if (Number(candidate.current_stock) <= 0) {
      setError(`"${candidate.name}" is currently out of stock.`);
      return;
    }
    addToCart(candidate);
    setSearch("");
  };

  const handleCompleteSale = async (e: FormEvent) => {
    e.preventDefault();
    if (cart.length === 0) return;
    if (paymentMethod === "credit" && !customerId) {
      setError("Please select a Customer before completing a Credit (Udhaar) sale.");
      return;
    }
    const pickedCustomer = customers.find((c) => c.id === customerId) ?? null;
    setSubmittingSale(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const created = await salesApi.create({
        customer_id: customerId || null,
        payment_method: paymentMethod,
        discount_amount: orderDiscount || "0.00",
        notes: notes.trim() || undefined,
        items: cart.map((c) => ({
          product_id: c.product.id,
          quantity: c.quantity,
          discount_amount: c.discount_amount || "0.00",
        })),
      });
      setCart([]);
      setCustomerId("");
      setOrderDiscount("0.00");
      setNotes("");
      setSuccessMsg(
        `Sale ${created.sale_number} recorded (${formatINR(created.total_amount)})`
      );
      setReceiptSale({
        sale: created,
        customerPhone: pickedCustomer?.phone ?? null,
      });
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSubmittingSale(false);
    }
  };

  const handleRefund = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedSale) return;
    setRefunding(true);
    setError(null);
    try {
      const updated = await salesApi.refund(selectedSale.id, refundReason);
      setSelectedSale(updated);
      setRefundReason("");
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setRefunding(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold text-slate-900 sm:text-2xl">
            Sales & Quick POS
          </h2>
          <p className="text-sm text-slate-500">
            Deterministic retail checkout with automatic stock deduction and refunds
          </p>
        </div>

        <div className="flex w-full rounded-lg border border-slate-200 bg-white p-1 sm:inline-flex sm:w-auto">
          <button
            type="button"
            onClick={() => setTab("pos")}
            className={`flex-1 rounded-md px-3.5 py-2 text-center text-sm font-medium transition sm:flex-initial sm:py-1.5 ${
              tab === "pos"
                ? "bg-brand-600 text-white"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Quick POS
          </button>
          <button
            type="button"
            onClick={() => setTab("history")}
            className={`flex-1 rounded-md px-3.5 py-2 text-center text-sm font-medium transition sm:flex-initial sm:py-1.5 ${
              tab === "history"
                ? "bg-brand-600 text-white"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Sales History ({sales.length})
          </button>
        </div>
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

      {tab === "pos" ? (
        <div className="grid gap-5 lg:grid-cols-12">
          {/* Product Picker */}
          <div className="space-y-3 lg:col-span-7">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                ref={searchInputRef}
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                onKeyDown={handleSearchKeyDown}
                placeholder="Scan barcode or search by name / SKU (Press F2 or /)..."
                className="w-full rounded-xl border border-slate-300 bg-white py-2 pl-9 pr-20 text-sm shadow-sm focus:border-[#24123A] focus:outline-none focus:ring-2 focus:ring-[#FFD76A]"
              />
              <span className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 rounded-md border border-slate-200 bg-slate-50 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-slate-500">
                F2 / /
              </span>
            </div>

            {loading ? (
              <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
                Loading products...
              </div>
            ) : filteredProducts.length === 0 ? (
              <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
                No products match your search.
              </div>
            ) : (
              <div className="grid gap-3 sm:grid-cols-2">
                {filteredProducts.map((prod) => {
                  const outOfStock = Number(prod.current_stock) <= 0;
                  return (
                    <button
                      key={prod.id}
                      type="button"
                      disabled={outOfStock}
                      onClick={() => addToCart(prod)}
                      className="flex items-center justify-between rounded-xl border border-slate-200 bg-white p-3.5 text-left shadow-sm transition hover:border-brand-500 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      <div className="min-w-0 pr-2">
                        <p className="truncate text-sm font-semibold text-slate-900">
                          {prod.name}
                        </p>
                        <p className="text-xs text-slate-500">
                          {prod.sku} · Stock: {formatQty(prod.current_stock)}{" "}
                          {prod.unit_symbol}
                        </p>
                      </div>
                      <div className="shrink-0 text-right">
                        <p className="text-sm font-bold text-brand-700">
                          {formatINR(prod.selling_price)}
                        </p>
                        <span className="inline-flex items-center gap-0.5 text-[11px] font-medium text-brand-600">
                          <Plus className="h-3 w-3" /> Add
                        </span>
                      </div>
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          {/* Checkout Cart */}
          <form
            onSubmit={handleCompleteSale}
            className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-4 shadow-sm lg:col-span-5"
          >
            <div className="space-y-4">
              <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                <h3 className="flex items-center gap-2 text-base font-bold text-slate-900">
                  <ShoppingCart className="h-4 w-4 text-brand-600" />
                  Current Bill ({cart.length})
                </h3>
                {cart.length > 0 && (
                  <button
                    type="button"
                    onClick={() => setCart([])}
                    className="text-xs font-medium text-red-600 hover:underline"
                  >
                    Clear
                  </button>
                )}
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Customer{" "}
                  {paymentMethod === "credit" && (
                    <span className="font-bold text-[#9F1239]">
                      * (Required for Credit)
                    </span>
                  )}
                </label>
                <select
                  value={customerId}
                  onChange={(e) => setCustomerId(e.target.value)}
                  className={`w-full rounded-lg border bg-white px-3 py-2 text-sm ${
                    paymentMethod === "credit" && !customerId
                      ? "border-[#FF5C8A] ring-1 ring-[#FF5C8A]/30"
                      : "border-slate-300"
                  }`}
                >
                  <option value="">
                    {paymentMethod === "credit"
                      ? "Select customer for Udhaar..."
                      : "Walk-in Customer"}
                  </option>
                  {customers.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} {c.phone ? `(${c.phone})` : ""}
                    </option>
                  ))}
                </select>
              </div>

              {cart.length === 0 ? (
                <div className="rounded-lg border border-dashed border-slate-200 p-6 text-center text-xs text-slate-500">
                  Select products on the left to build a bill.
                </div>
              ) : (
                <div className="max-h-64 space-y-2.5 overflow-y-auto pr-1">
                  {cart.map((line) => (
                    <div
                      key={line.product.id}
                      className="rounded-lg border border-slate-200 p-2.5"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="truncate text-sm font-semibold text-slate-900">
                            {line.product.name}
                          </p>
                          <p className="text-xs text-slate-500">
                            {formatINR(line.product.selling_price)} /{" "}
                            {line.product.unit_symbol} · Tax{" "}
                            {line.product.tax_rate}%
                          </p>
                        </div>
                        <button
                          type="button"
                          onClick={() => removeCartLine(line.product.id)}
                          className="text-slate-400 hover:text-red-600"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                      <div className="mt-2 grid grid-cols-2 gap-2">
                        <div>
                          <label className="block text-[11px] text-slate-500">
                            Qty ({line.product.unit_symbol})
                          </label>
                          <input
                            type="number"
                            step="0.001"
                            min="0.001"
                            required
                            value={line.quantity}
                            onChange={(e) =>
                              updateCartLine(line.product.id, {
                                quantity: e.target.value,
                              })
                            }
                            className="w-full rounded border border-slate-300 px-2 py-1 text-sm"
                          />
                        </div>
                        <div>
                          <label className="block text-[11px] text-slate-500">
                            Line Discount (₹)
                          </label>
                          <input
                            type="number"
                            step="0.01"
                            min="0"
                            value={line.discount_amount}
                            onChange={(e) =>
                              updateCartLine(line.product.id, {
                                discount_amount: e.target.value,
                              })
                            }
                            className="w-full rounded border border-slate-300 px-2 py-1 text-sm"
                          />
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Order Discount (₹)
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    value={orderDiscount}
                    onChange={(e) => setOrderDiscount(e.target.value)}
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
                    placeholder="Bill note or UPI ref"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>
            </div>

            <div className="mt-4 space-y-3 border-t border-slate-200 pt-4 text-sm">
              <div className="space-y-1.5">
                <div className="flex justify-between text-slate-600">
                  <span>Subtotal</span>
                  <span>{formatINR(totals.subtotal)}</span>
                </div>
                <div className="flex justify-between text-slate-600">
                  <span>Discount</span>
                  <span>-{formatINR(totals.discount)}</span>
                </div>
                <div className="flex justify-between text-slate-600">
                  <span>Tax</span>
                  <span>{formatINR(totals.tax)}</span>
                </div>
                <div className="flex justify-between border-t border-slate-100 pt-2 text-base font-bold text-slate-900">
                  <span>Total</span>
                  <span>{formatINR(totals.total)}</span>
                </div>
              </div>

              {/* 3-Way Payment Mode Selector */}
              <div>
                <p className="mb-1.5 text-xs font-bold uppercase tracking-wide text-slate-500">
                  Payment Mode
                </p>
                <div
                  className="grid grid-cols-3 gap-1.5 rounded-xl bg-[#FFF4E0] p-1"
                  role="radiogroup"
                  aria-label="Payment mode"
                >
                  {POS_PAYMENT_MODES.map((mode) => {
                    const selected = paymentMethod === mode.id;
                    return (
                      <button
                        key={mode.id}
                        type="button"
                        role="radio"
                        aria-checked={selected}
                        onClick={() => {
                          setPaymentMethod(mode.id);
                          setError(null);
                        }}
                        className={`rounded-lg px-2 py-2 text-xs font-bold transition ${
                          selected
                            ? "bg-[#24123A] text-white shadow-sm"
                            : "text-[#24123A]/80 hover:bg-white/70"
                        }`}
                      >
                        {mode.label}
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Dynamic UPI QR Panel */}
              {paymentMethod === "upi" && totals.total > 0 && (
                <div className="rounded-2xl border border-[#2EC4A6]/40 bg-[#FFFDF7] p-3.5 text-center">
                  {upiUri ? (
                    <div className="flex flex-col items-center gap-2">
                      <div className="rounded-xl border border-slate-200 bg-white p-2 shadow-sm">
                        <QRCodeSVG
                          value={upiUri}
                          size={148}
                          level="M"
                          includeMargin
                        />
                      </div>
                      <div>
                        <p className="inline-flex items-center gap-1 text-xs font-extrabold text-[#24123A]">
                          <QrCode className="h-3.5 w-3.5 text-[#1F7A5A]" />
                          Pay {formatINR(totals.total)} via UPI
                        </p>
                        <p className="mt-0.5 font-mono text-[11px] font-semibold text-slate-600">
                          {storeUpiId}
                        </p>
                      </div>
                    </div>
                  ) : (
                    <p className="text-xs font-medium text-amber-800">
                      Add your Store UPI ID in <strong>Store Settings</strong> to
                      display a scannable payment QR code.
                    </p>
                  )}
                </div>
              )}

              <button
                type="submit"
                disabled={
                  cart.length === 0 ||
                  submittingSale ||
                  (paymentMethod === "credit" && !customerId)
                }
                className="w-full rounded-xl bg-[#24123A] px-4 py-3 text-sm font-bold text-white shadow-sm transition hover:bg-[#3A2159] disabled:cursor-not-allowed disabled:opacity-50"
              >
                {submittingSale ? "Recording Sale..." : "Complete Sale"}
              </button>
            </div>
          </form>
        </div>
      ) : (
        /* Sales History */
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
          {sales.length === 0 ? (
            <div className="p-10 text-center text-sm text-slate-500">
              No sales recorded yet.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
                <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Sale #</th>
                    <th className="px-4 py-3">Date</th>
                    <th className="px-4 py-3">Customer</th>
                    <th className="px-4 py-3">Payment</th>
                    <th className="px-4 py-3 text-right">Total</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {sales.map((sale) => (
                    <tr key={sale.id} className="hover:bg-slate-50/60">
                      <td className="px-4 py-3 font-mono text-xs font-semibold text-slate-900">
                        {sale.sale_number}
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-500">
                        {formatDateTimeIST(sale.created_at)}
                      </td>
                      <td className="px-4 py-3 text-slate-700">
                        {sale.customer_name ?? "Walk-in"}
                      </td>
                      <td className="px-4 py-3 uppercase text-xs text-slate-600">
                        {sale.payment_method}
                      </td>
                      <td className="px-4 py-3 text-right font-semibold text-slate-900">
                        {formatINR(sale.total_amount)}
                      </td>
                      <td className="px-4 py-3">
                        {sale.status === "refunded" ? (
                          <span className="inline-flex rounded-full bg-red-50 px-2.5 py-0.5 text-xs font-medium text-red-700">
                            Refunded
                          </span>
                        ) : (
                          <span className="inline-flex rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700">
                            Completed
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <div className="inline-flex items-center gap-1.5">
                          {!isCashier && sale.status === "completed" && (
                            <button
                              type="button"
                              onClick={() => setReturnSale(sale)}
                              className="inline-flex items-center gap-1 rounded-md border border-[#24123A]/20 bg-[#FFF4E0]/70 px-2.5 py-1 text-xs font-semibold text-[#24123A] hover:bg-[#FFD76A]/60"
                            >
                              <RotateCcw className="h-3 w-3" />
                              Process Return
                            </button>
                          )}
                          <button
                            type="button"
                            onClick={() => {
                              const matchedCust = customers.find(
                                (c) => c.id === sale.customer_id
                              );
                              setReceiptSale({
                                sale,
                                customerPhone: matchedCust?.phone ?? null,
                              });
                            }}
                            className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-[#FFF4E0]"
                          >
                            <Receipt className="h-3.5 w-3.5" />
                            Receipt
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setSelectedSale(sale);
                              setRefundReason("");
                            }}
                            className="rounded-md border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                          >
                            {isCashier ? "Details" : "View / Refund"}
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
      )}

      {/* Sale Detail & Refund Modal */}
      {selectedSale && (
        <ModalPortal>
          <div className="fixed inset-0 z-[100] !m-0 flex items-center justify-center bg-slate-900/50 backdrop-blur-[2px] p-4">
            <div className="relative z-[101] max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between border-b border-slate-200 pb-3">
              <div>
                <h3 className="text-lg font-bold text-slate-900">
                  Sale {selectedSale.sale_number}
                </h3>
                <p className="text-xs text-slate-500">
                  {formatDateTimeIST(selectedSale.created_at)} ·{" "}
                  {selectedSale.customer_name ?? "Walk-in Customer"}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedSale(null)}
                className="rounded p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="space-y-2">
              {selectedSale.items.map((item) => (
                <div
                  key={item.id}
                  className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 text-sm"
                >
                  <div>
                    <p className="font-medium text-slate-900">
                      {item.product_name}
                    </p>
                    <p className="text-xs text-slate-500">
                      {formatQty(item.quantity)} {item.unit_symbol} ×{" "}
                      {formatINR(item.unit_price)}
                    </p>
                  </div>
                  <p className="font-semibold text-slate-900">
                    {formatINR(item.line_total)}
                  </p>
                </div>
              ))}
            </div>

            <div className="mt-4 space-y-1 border-t border-slate-200 pt-3 text-sm">
              <div className="flex justify-between text-slate-600">
                <span>Subtotal</span>
                <span>{formatINR(selectedSale.subtotal)}</span>
              </div>
              <div className="flex justify-between text-slate-600">
                <span>Discount</span>
                <span>-{formatINR(selectedSale.discount_amount)}</span>
              </div>
              <div className="flex justify-between text-slate-600">
                <span>Tax</span>
                <span>{formatINR(selectedSale.tax_amount)}</span>
              </div>
              <div className="flex justify-between font-bold text-slate-900">
                <span>Total Paid ({selectedSale.payment_method.toUpperCase()})</span>
                <span>{formatINR(selectedSale.total_amount)}</span>
              </div>
            </div>

            {!isCashier && selectedSale.status === "completed" ? (
              <form
                onSubmit={handleRefund}
                className="mt-5 space-y-3 border-t border-slate-200 pt-4"
              >
                <label className="block text-xs font-semibold uppercase tracking-wider text-red-700">
                  Issue Full Refund & Restore Stock
                </label>
                <input
                  type="text"
                  required
                  minLength={2}
                  value={refundReason}
                  onChange={(e) => setRefundReason(e.target.value)}
                  placeholder="Reason for refund (e.g. Damaged packaging)"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <button
                  type="submit"
                  disabled={refunding}
                  className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-red-600 px-4 py-2 text-sm font-semibold text-white hover:bg-red-700 disabled:opacity-60"
                >
                  <RotateCcw className="h-4 w-4" />
                  {refunding ? "Processing Refund..." : "Refund Sale"}
                </button>
              </form>
            ) : (
              <div className="mt-5 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">
                <p className="font-semibold">Refunded</p>
                {selectedSale.refunds.map((r) => (
                  <p key={r.id} className="mt-1">
                    {formatINR(r.refund_amount)} — {r.reason}
                  </p>
                ))}
              </div>
            )}
          </div>
        </div>
        </ModalPortal>
      )}

      {/* Post-Sale Thermal Receipt & WhatsApp Share Modal */}
      <BillReceiptModal
        sale={receiptSale?.sale ?? null}
        store={activeBusiness}
        customerPhone={receiptSale?.customerPhone}
        onClose={() => setReceiptSale(null)}
      />

      {/* Itemized Return / Credit Note Modal */}
      <ProcessReturnModal
        target={returnSale ? { kind: "sale", sale: returnSale } : null}
        onClose={() => setReturnSale(null)}
        onSuccess={async (msg) => {
          setReturnSale(null);
          setSuccessMsg(msg);
          await loadData();
        }}
      />
    </div>
  );
}
