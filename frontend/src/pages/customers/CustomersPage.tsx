import { BookOpen, MessageCircle, Plus, Search, User, X } from "lucide-react";
import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";

import { ModalPortal } from "../../components/common/ModalPortal";
import { extractErrorMessage, partiesApi } from "../../services/apiClient";
import { useAuthStore } from "../../stores/authStore";
import {
  getTabCache,
  useDashboardCacheStore,
} from "../../stores/dashboardCacheStore";
import type { Customer, CustomerDetail } from "../../types/api";
import { formatDateTimeIST, formatINR } from "../../utils/format";
import { openWhatsAppPaymentReminder } from "../../utils/whatsapp";
import { CustomerKhataDrawer } from "./CustomerKhataDrawer";

export function CustomersPage() {
  const { activeBusinessId, businesses, user, isDemo } = useAuthStore();
  const activeBusiness =
    businesses.find((b) => b.id === activeBusinessId) ?? null;
  const isDemoSession =
    isDemo || user?.email.toLowerCase() === "demo@easybiz.in";
  const storeUpiId =
    activeBusiness?.upi_id || (isDemoSession ? "sharma.kirana@okaxis" : null);
  const setTabCache = useDashboardCacheStore((s) => s.setTabCache);
  const initialCache = getTabCache(activeBusinessId, "customers");

  const [customers, setCustomers] = useState<Customer[]>(
    initialCache?.customers ?? []
  );
  const [selectedDetail, setSelectedDetail] = useState<CustomerDetail | null>(
    null
  );
  const [khataCustomerId, setKhataCustomerId] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [loading, setLoading] = useState(!initialCache);
  const [error, setError] = useState<string | null>(null);

  // Add Customer modal
  const [showAdd, setShowAdd] = useState(false);
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [gstin, setGstin] = useState("");
  const [addressLine, setAddressLine] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    const trimmed = search.trim();
    if (!trimmed) {
      setDebouncedSearch("");
      return;
    }
    const timer = window.setTimeout(() => setDebouncedSearch(trimmed), 250);
    return () => window.clearTimeout(timer);
  }, [search]);

  const loadCustomers = useCallback(async () => {
    if (!activeBusinessId) return;
    const isDefaultView = !debouncedSearch;
    const cached = isDefaultView
      ? getTabCache(activeBusinessId, "customers")
      : undefined;
    if (cached) {
      setCustomers(cached.customers);
      setLoading(false);
    } else if (!cached && customers.length === 0) {
      setLoading(true);
    }
    setError(null);
    try {
      const list = await partiesApi.listCustomers(debouncedSearch || undefined);
      setCustomers(list);
      if (isDefaultView) {
        setTabCache(activeBusinessId, "customers", { customers: list });
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [activeBusinessId, debouncedSearch, setTabCache]);

  useEffect(() => {
    loadCustomers();
  }, [loadCustomers]);

  const displayedCustomers = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return customers;
    return customers.filter(
      (c) =>
        c.name.toLowerCase().includes(q) ||
        (c.phone && c.phone.toLowerCase().includes(q)) ||
        (c.email && c.email.toLowerCase().includes(q))
    );
  }, [customers, search]);

  const handleSelectCustomer = async (customerId: string) => {
    setError(null);
    setKhataCustomerId(customerId);
    try {
      const detail = await partiesApi.getCustomer(customerId);
      setSelectedDetail(detail);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const created = await partiesApi.createCustomer({
        name,
        phone: phone.trim() || undefined,
        email: email.trim() || undefined,
        gstin: gstin.trim() || undefined,
        addresses: addressLine.trim()
          ? [{ label: "Primary", line1: addressLine.trim() }]
          : [],
      });
      setShowAdd(false);
      setName("");
      setPhone("");
      setEmail("");
      setGstin("");
      setAddressLine("");
      await loadCustomers();
      setSelectedDetail(created);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold text-slate-900 sm:text-2xl">
            Customers
          </h2>
          <p className="text-sm text-slate-500">
            Customer profiles, addresses, and purchase summaries
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowAdd(true)}
          className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-3.5 py-2 text-sm font-semibold text-white hover:bg-brand-700"
        >
          <Plus className="h-4 w-4" />
          Add Customer
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-12">
        <div className="space-y-3 lg:col-span-7">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search customers by name, phone, or email..."
              className="w-full rounded-xl border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm shadow-sm focus:border-brand-500 focus:outline-none"
            />
          </div>

          <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
            {loading ? (
              <div className="p-8 text-center text-sm text-slate-500">
                Loading customers...
              </div>
            ) : displayedCustomers.length === 0 ? (
              <div className="p-10 text-center">
                <User className="mx-auto h-10 w-10 text-slate-300" />
                <p className="mt-2 text-sm font-medium text-slate-700">
                  No customers yet
                </p>
              </div>
            ) : (
              <div className="divide-y divide-slate-100">
                {displayedCustomers.map((c) => {
                  const due = Number(c.outstanding_balance ?? 0);
                  return (
                    <div
                      key={c.id}
                      onClick={() => handleSelectCustomer(c.id)}
                      className={`flex cursor-pointer items-center justify-between gap-3 px-4 py-3 text-left transition hover:bg-slate-50 ${
                        selectedDetail?.id === c.id ? "bg-brand-50/50" : ""
                      }`}
                    >
                      <div className="min-w-0">
                        <p className="truncate text-sm font-semibold text-slate-900">
                          {c.name}
                        </p>
                        <p className="text-xs text-slate-500">
                          {c.phone ?? "No phone"}{" "}
                          {c.email ? `· ${c.email}` : ""}
                        </p>
                      </div>
                      <div className="flex shrink-0 items-center gap-2">
                        {due > 0 ? (
                          <span className="rounded-full bg-[#FF5C8A]/15 px-2.5 py-0.5 text-xs font-extrabold tabular-nums text-[#9F1239]">
                            Due {formatINR(due)}
                          </span>
                        ) : (
                          <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-700">
                            Settled
                          </span>
                        )}
                        <span className="inline-flex items-center gap-1 text-xs font-semibold text-[#24123A]">
                          <BookOpen className="h-3.5 w-3.5 text-[#1F7A5A]" />
                          Khata →
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>

        {/* Customer Detail & Purchase Summary */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-5">
          {selectedDetail ? (
            <div className="space-y-4">
              <div className="border-b border-slate-100 pb-3">
                <h3 className="text-lg font-bold text-slate-900">
                  {selectedDetail.name}
                </h3>
                <p className="text-xs text-slate-500">
                  {selectedDetail.phone ?? "No phone"} ·{" "}
                  {selectedDetail.email ?? "No email"}
                </p>
                {selectedDetail.gstin && (
                  <p className="mt-1 font-mono text-xs text-slate-600">
                    GSTIN: {selectedDetail.gstin}
                  </p>
                )}
              </div>

              <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3">
                <div className="rounded-lg bg-slate-50 p-3">
                  <p className="text-[11px] font-semibold uppercase text-slate-400">
                    Total Spent
                  </p>
                  <p className="mt-1 text-sm font-bold text-slate-900">
                    {formatINR(selectedDetail.purchase_summary.total_spent)}
                  </p>
                </div>
                <div className="rounded-lg bg-slate-50 p-3">
                  <p className="text-[11px] font-semibold uppercase text-slate-400">
                    Orders
                  </p>
                  <p className="mt-1 text-sm font-bold text-slate-900">
                    {selectedDetail.purchase_summary.completed_orders}
                  </p>
                </div>
                <div
                  className={`col-span-2 rounded-lg p-3 sm:col-span-1 ${
                    Number(selectedDetail.outstanding_balance ?? 0) > 0
                      ? "bg-[#FF5C8A]/10"
                      : "bg-emerald-50"
                  }`}
                >
                  <p className="text-[11px] font-semibold uppercase text-slate-500">
                    Khata Due
                  </p>
                  <p
                    className={`mt-1 text-sm font-extrabold tabular-nums ${
                      Number(selectedDetail.outstanding_balance ?? 0) > 0
                        ? "text-[#9F1239]"
                        : "text-emerald-700"
                    }`}
                  >
                    {formatINR(selectedDetail.outstanding_balance ?? 0)}
                  </p>
                </div>
              </div>

              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => setKhataCustomerId(selectedDetail.id)}
                  className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-[#24123A] px-3 py-2 text-xs font-bold text-white hover:bg-[#3A2159]"
                >
                  <BookOpen className="h-3.5 w-3.5 text-[#FFD76A]" />
                  Open Khata &amp; Record Payment
                </button>
                {Number(selectedDetail.outstanding_balance ?? 0) > 0 && (
                  <button
                    type="button"
                    onClick={() =>
                      openWhatsAppPaymentReminder({
                        customerName: selectedDetail.name,
                        customerPhone: selectedDetail.phone,
                        pendingAmount: selectedDetail.outstanding_balance,
                        storeName: activeBusiness?.name,
                        storeUpiId,
                      })
                    }
                    className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-[#1F7A5A] px-3 py-2 text-xs font-bold text-white hover:bg-[#176047]"
                  >
                    <MessageCircle className="h-3.5 w-3.5" />
                    WhatsApp Reminder
                  </button>
                )}
              </div>

              {selectedDetail.addresses.length > 0 && (
                <div>
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Addresses
                  </h4>
                  <ul className="mt-1.5 space-y-1 text-xs text-slate-600">
                    {selectedDetail.addresses.map((a) => (
                      <li key={a.id}>
                        <span className="font-medium text-slate-800">
                          {a.label}:
                        </span>{" "}
                        {a.line1}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <div>
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Recent Purchases
                </h4>
                {selectedDetail.recent_sales.length === 0 ? (
                  <p className="mt-2 text-xs text-slate-500">
                    No purchases recorded for this customer yet.
                  </p>
                ) : (
                  <div className="mt-2 space-y-2">
                    {selectedDetail.recent_sales.map((s) => (
                      <div
                        key={s.id}
                        className="flex items-center justify-between rounded-lg border border-slate-100 px-3 py-2 text-xs"
                      >
                        <div>
                          <p className="font-mono font-semibold text-slate-900">
                            {s.sale_number}
                          </p>
                          <p className="text-slate-500">
                            {formatDateTimeIST(s.created_at)}
                          </p>
                        </div>
                        <div className="text-right">
                          <p className="font-semibold text-slate-900">
                            {formatINR(s.total_amount)}
                          </p>
                          <p className="capitalize text-slate-500">{s.status}</p>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ) : (
            <div className="flex h-full min-h-[200px] items-center justify-center text-center text-sm text-slate-400">
              Select a customer to view their purchase summary and history.
            </div>
          )}
        </div>
      </div>

      {/* Customer Khata Ledger Drawer */}
      <CustomerKhataDrawer
        customerId={khataCustomerId}
        initialDetail={
          selectedDetail && selectedDetail.id === khataCustomerId
            ? selectedDetail
            : null
        }
        onClose={() => setKhataCustomerId(null)}
        onUpdated={(updated) => {
          setSelectedDetail(updated);
          loadCustomers();
        }}
      />

      {/* Add Customer Modal */}
      {showAdd && (
        <ModalPortal>
          <div className="fixed inset-0 z-[100] !m-0 flex items-center justify-center bg-slate-900/50 backdrop-blur-[2px] p-4">
            <div className="relative z-[101] max-h-[90vh] w-full max-w-md overflow-y-auto rounded-xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-lg font-bold text-slate-900">Add Customer</h3>
              <button
                type="button"
                onClick={() => setShowAdd(false)}
                className="rounded p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleCreate} className="space-y-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Name *
                </label>
                <input
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Rohan Verma"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Phone
                  </label>
                  <input
                    type="tel"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="+91 98765 00001"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Email
                  </label>
                  <input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="rohan@example.com"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  GSTIN (optional)
                </label>
                <input
                  type="text"
                  maxLength={15}
                  value={gstin}
                  onChange={(e) => setGstin(e.target.value.toUpperCase())}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm uppercase"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Address (optional)
                </label>
                <input
                  type="text"
                  value={addressLine}
                  onChange={(e) => setAddressLine(e.target.value)}
                  placeholder="14, Satellite Road, Ahmedabad"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <div className="flex justify-end gap-2 pt-3">
                <button
                  type="button"
                  onClick={() => setShowAdd(false)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white"
                >
                  {saving ? "Saving..." : "Save Customer"}
                </button>
              </div>
            </form>
          </div>
        </div>
        </ModalPortal>
      )}
    </div>
  );
}
