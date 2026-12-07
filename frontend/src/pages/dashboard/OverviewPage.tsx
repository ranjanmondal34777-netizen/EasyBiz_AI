import { Building2, MapPin, ShieldCheck, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";

import { DashboardLayout, NavSection } from "../../layouts/DashboardLayout";
import { businessApi, extractErrorMessage } from "../../services/apiClient";
import { useAuthStore } from "../../stores/authStore";
import type { BusinessDetail } from "../../types/api";

const UPCOMING_MODULES: Record<
  Exclude<NavSection, "overview">,
  { title: string; phase: string; description: string }
> = {
  inventory: {
    title: "Inventory Management",
    phase: "Phase 2",
    description:
      "Products, variants, units, warehouses, stock movements, batch/expiry tracking, and reorder alerts.",
  },
  sales: {
    title: "Sales & POS",
    phase: "Phase 2",
    description:
      "Sales records, returns, discounts, and customer purchase history.",
  },
  billing: {
    title: "GST Billing & Invoicing",
    phase: "Phase 3",
    description:
      "CGST/SGST/IGST calculations, HSN/SAC codes, receipts, credit/debit notes, and PDF exports.",
  },
  finance: {
    title: "Finance & Double-Entry Ledger",
    phase: "Phase 3",
    description:
      "Expenses, payments, balanced journal entries, receivables, and financial reports.",
  },
  customers: {
    title: "Customer Directory",
    phase: "Phase 2",
    description:
      "Customer profiles, addresses, transaction history, segmentation, and follow-ups.",
  },
  suppliers: {
    title: "Suppliers & Procurement",
    phase: "Phase 2",
    description:
      "Supplier profiles, quotations, purchase orders, and payment tracking.",
  },
  "ai-assistant": {
    title: "AI Assistant & Agent Approvals",
    phase: "Phase 4",
    description:
      "Natural-language business queries, LangGraph multi-agent orchestration, and human-in-the-loop approvals.",
  },
};

export function OverviewPage() {
  const { activeBusinessId, setBusinesses } = useAuthStore();
  const [activeSection, setActiveSection] = useState<NavSection>("overview");
  const [business, setBusiness] = useState<BusinessDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const list = await businessApi.list();
        if (!cancelled) setBusinesses(list);
      } catch {
        // Handled by interceptor if auth expired
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, [setBusinesses]);

  useEffect(() => {
    if (!activeBusinessId) {
      setBusiness(null);
      return;
    }
    let cancelled = false;
    async function loadDetail() {
      setLoading(true);
      setError(null);
      try {
        const detail = await businessApi.getDetail(activeBusinessId!);
        if (!cancelled) setBusiness(detail);
      } catch (err) {
        if (!cancelled) setError(extractErrorMessage(err));
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    loadDetail();
    return () => {
      cancelled = true;
    };
  }, [activeBusinessId]);

  return (
    <DashboardLayout
      activeSection={activeSection}
      onSelectSection={setActiveSection}
    >
      {activeSection !== "overview" ? (
        <div className="mx-auto max-w-2xl rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-brand-600">
            <Sparkles className="h-4 w-4" />
            {UPCOMING_MODULES[activeSection].phase} Roadmap
          </div>
          <h2 className="mt-2 text-xl font-bold text-slate-900">
            {UPCOMING_MODULES[activeSection].title}
          </h2>
          <p className="mt-2 text-sm text-slate-600">
            {UPCOMING_MODULES[activeSection].description}
          </p>
          <button
            type="button"
            onClick={() => setActiveSection("overview")}
            className="mt-6 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
          >
            Back to Overview
          </button>
        </div>
      ) : (
        <div className="space-y-6">
          <div>
            <h2 className="text-xl font-bold text-slate-900 sm:text-2xl">
              Business Overview
            </h2>
            <p className="mt-1 text-sm text-slate-500">
              Phase 1 Foundation · Tenant-isolated workspace shell
            </p>
          </div>

          {error && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
              {error}
            </div>
          )}

          {loading ? (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {[1, 2, 3].map((i) => (
                <div
                  key={i}
                  className="h-32 animate-pulse rounded-xl border border-slate-200 bg-white"
                />
              ))}
            </div>
          ) : business ? (
            <>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                  <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                    <Building2 className="h-4 w-4 text-brand-600" />
                    Active Business
                  </div>
                  <p className="mt-2 text-lg font-bold text-slate-900">
                    {business.name}
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    Type: {business.business_type} · GSTIN:{" "}
                    {business.gstin ?? "Not provided"}
                  </p>
                </div>

                <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                  <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                    <ShieldCheck className="h-4 w-4 text-emerald-600" />
                    Tenant & Access Context
                  </div>
                  <p className="mt-2 text-lg font-bold capitalize text-slate-900">
                    {business.role}
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    Currency: {business.currency} · Timezone: {business.timezone}
                  </p>
                </div>

                <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm sm:col-span-2 lg:col-span-1">
                  <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                    <MapPin className="h-4 w-4 text-amber-600" />
                    Branches ({business.branches.length})
                  </div>
                  <ul className="mt-2 space-y-1">
                    {business.branches.map((branch) => (
                      <li
                        key={branch.id}
                        className="flex items-center justify-between text-sm text-slate-800"
                      >
                        <span className="font-medium">{branch.name}</span>
                        {branch.is_default && (
                          <span className="rounded bg-brand-50 px-1.5 py-0.5 text-[11px] font-medium text-brand-700">
                            Default
                          </span>
                        )}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <h3 className="text-sm font-semibold text-slate-900">
                  Upcoming MVP Modules
                </h3>
                <p className="mt-1 text-xs text-slate-500">
                  Core business software operates deterministically and remains
                  available independent of AI services.
                </p>
                <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  {(
                    Object.entries(UPCOMING_MODULES) as [
                      Exclude<NavSection, "overview">,
                      (typeof UPCOMING_MODULES)["inventory"],
                    ][]
                  ).map(([key, mod]) => (
                    <button
                      key={key}
                      type="button"
                      onClick={() => setActiveSection(key)}
                      className="rounded-lg border border-slate-200 p-3.5 text-left transition hover:border-brand-500 hover:bg-brand-50/30"
                    >
                      <span className="text-[11px] font-semibold uppercase text-brand-600">
                        {mod.phase}
                      </span>
                      <p className="mt-1 text-sm font-semibold text-slate-900">
                        {mod.title}
                      </p>
                    </button>
                  ))}
                </div>
              </div>
            </>
          ) : null}
        </div>
      )}
    </DashboardLayout>
  );
}
