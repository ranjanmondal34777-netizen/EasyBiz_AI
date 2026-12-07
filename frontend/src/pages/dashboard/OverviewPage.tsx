import {
  AlertTriangle,
  Building2,
  IndianRupee,
  Package,
  ShoppingCart,
  Sparkles,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { DashboardLayout, NavSection } from "../../layouts/DashboardLayout";
import {
  businessApi,
  extractErrorMessage,
  inventoryApi,
  salesApi,
} from "../../services/apiClient";
import { useAuthStore } from "../../stores/authStore";
import type { BusinessDetail, Product, Sale } from "../../types/api";
import { formatDateTimeIST, formatINR } from "../../utils/format";
import { CustomersPage } from "../customers/CustomersPage";
import { InventoryPage } from "../inventory/InventoryPage";
import { SalesPage } from "../sales/SalesPage";
import { SuppliersPage } from "../suppliers/SuppliersPage";

const UPCOMING_MODULES: Record<
  "billing" | "finance" | "ai-assistant",
  { title: string; phase: string; description: string }
> = {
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
  "ai-assistant": {
    title: "AI Assistant & Agent Approvals",
    phase: "Phase 4",
    description:
      "Natural-language business queries, LangGraph multi-agent orchestration, and human-in-the-loop approvals.",
  },
};

function isSameISTDate(iso: string, now: Date): boolean {
  const fmt = (d: Date) =>
    d.toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
  return fmt(new Date(iso)) === fmt(now);
}

export function OverviewPage() {
  const { activeBusinessId, setBusinesses } = useAuthStore();
  const [activeSection, setActiveSection] = useState<NavSection>("overview");
  const [business, setBusiness] = useState<BusinessDetail | null>(null);
  const [products, setProducts] = useState<Product[]>([]);
  const [recentSales, setRecentSales] = useState<Sale[]>([]);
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
    if (!activeBusinessId || activeSection !== "overview") {
      return;
    }
    let cancelled = false;
    async function loadOverview() {
      setLoading(true);
      setError(null);
      try {
        const [detail, prods, sales] = await Promise.all([
          businessApi.getDetail(activeBusinessId!),
          inventoryApi.listProducts(),
          salesApi.list(10),
        ]);
        if (!cancelled) {
          setBusiness(detail);
          setProducts(prods);
          setRecentSales(sales);
        }
      } catch (err) {
        if (!cancelled) setError(extractErrorMessage(err));
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    loadOverview();
    return () => {
      cancelled = true;
    };
  }, [activeBusinessId, activeSection]);

  const kpis = useMemo(() => {
    const now = new Date();
    const todaysTotal = recentSales
      .filter(
        (s) => s.status === "completed" && isSameISTDate(s.created_at, now)
      )
      .reduce((acc, s) => acc + Number(s.total_amount), 0);

    const lowStockCount = products.filter((p) => p.is_low_stock).length;

    return {
      todaysSales: todaysTotal,
      totalProducts: products.length,
      lowStockCount,
    };
  }, [products, recentSales]);

  const renderContent = () => {
    if (activeSection === "inventory") return <InventoryPage />;
    if (activeSection === "sales") return <SalesPage />;
    if (activeSection === "customers") return <CustomersPage />;
    if (activeSection === "suppliers") return <SuppliersPage />;

    if (
      activeSection === "billing" ||
      activeSection === "finance" ||
      activeSection === "ai-assistant"
    ) {
      const mod = UPCOMING_MODULES[activeSection];
      return (
        <div className="mx-auto max-w-2xl rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-brand-600">
            <Sparkles className="h-4 w-4" />
            {mod.phase} Roadmap
          </div>
          <h2 className="mt-2 text-xl font-bold text-slate-900">{mod.title}</h2>
          <p className="mt-2 text-sm text-slate-600">{mod.description}</p>
          <button
            type="button"
            onClick={() => setActiveSection("overview")}
            className="mt-6 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
          >
            Back to Overview
          </button>
        </div>
      );
    }

    return (
      <div className="space-y-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-xl font-bold text-slate-900 sm:text-2xl">
              Business Overview
            </h2>
            <p className="mt-0.5 text-sm text-slate-500">
              {business
                ? `${business.name} · ${business.business_type} · GSTIN: ${
                    business.gstin ?? "Not set"
                  }`
                : "Core Operations Dashboard"}
            </p>
          </div>
          <button
            type="button"
            onClick={() => setActiveSection("sales")}
            className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
          >
            <ShoppingCart className="h-4 w-4" />
            Open Quick POS
          </button>
        </div>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        )}

        {loading ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[1, 2, 3, 4].map((i) => (
              <div
                key={i}
                className="h-28 animate-pulse rounded-xl border border-slate-200 bg-white"
              />
            ))}
          </div>
        ) : (
          <>
            {/* Live Phase 2 KPI Cards */}
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                  <IndianRupee className="h-4 w-4 text-emerald-600" />
                  Today&apos;s Sales
                </div>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {formatINR(kpis.todaysSales)}
                </p>
                <p className="mt-1 text-xs text-slate-500">IST (Asia/Kolkata)</p>
              </div>

              <button
                type="button"
                onClick={() => setActiveSection("inventory")}
                className="rounded-xl border border-slate-200 bg-white p-5 text-left shadow-sm transition hover:border-brand-500"
              >
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                  <Package className="h-4 w-4 text-brand-600" />
                  Total Products
                </div>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {kpis.totalProducts}
                </p>
                <p className="mt-1 text-xs text-brand-600">Manage catalog →</p>
              </button>

              <button
                type="button"
                onClick={() => setActiveSection("inventory")}
                className="rounded-xl border border-slate-200 bg-white p-5 text-left shadow-sm transition hover:border-amber-500"
              >
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                  <AlertTriangle className="h-4 w-4 text-amber-600" />
                  Low-Stock Alerts
                </div>
                <p
                  className={`mt-2 text-2xl font-bold ${
                    kpis.lowStockCount > 0 ? "text-amber-600" : "text-slate-900"
                  }`}
                >
                  {kpis.lowStockCount}
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  At or below reorder level
                </p>
              </button>

              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                  <Building2 className="h-4 w-4 text-indigo-600" />
                  Workspace Context
                </div>
                <p className="mt-2 text-lg font-bold capitalize text-slate-900">
                  {business?.role ?? "—"}
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  {business?.branches.length ?? 0} branch(es) ·{" "}
                  {business?.currency ?? "INR"}
                </p>
              </div>
            </div>

            {/* Recent Sales List */}
            <div className="rounded-xl border border-slate-200 bg-white shadow-sm">
              <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
                <h3 className="text-sm font-semibold text-slate-900">
                  Recent Sales
                </h3>
                <button
                  type="button"
                  onClick={() => setActiveSection("sales")}
                  className="text-xs font-medium text-brand-600 hover:underline"
                >
                  View all in Sales →
                </button>
              </div>

              {recentSales.length === 0 ? (
                <div className="p-8 text-center text-sm text-slate-500">
                  No sales recorded yet. Open Quick POS to record your first sale.
                </div>
              ) : (
                <div className="divide-y divide-slate-100">
                  {recentSales.slice(0, 6).map((sale) => (
                    <div
                      key={sale.id}
                      className="flex items-center justify-between px-5 py-3 text-sm"
                    >
                      <div>
                        <p className="font-mono text-xs font-semibold text-slate-900">
                          {sale.sale_number} ·{" "}
                          <span className="font-sans font-normal text-slate-600">
                            {sale.customer_name ?? "Walk-in"}
                          </span>
                        </p>
                        <p className="text-xs text-slate-400">
                          {formatDateTimeIST(sale.created_at)} ·{" "}
                          {sale.payment_method.toUpperCase()}
                        </p>
                      </div>
                      <div className="text-right">
                        <p className="font-semibold text-slate-900">
                          {formatINR(sale.total_amount)}
                        </p>
                        <span
                          className={`text-[11px] font-medium capitalize ${
                            sale.status === "refunded"
                              ? "text-red-600"
                              : "text-emerald-600"
                          }`}
                        >
                          {sale.status}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </>
        )}
      </div>
    );
  };

  return (
    <DashboardLayout
      activeSection={activeSection}
      onSelectSection={setActiveSection}
    >
      {renderContent()}
    </DashboardLayout>
  );
}
