import {
  AlertTriangle,
  Bot,
  FileText,
  IndianRupee,
  Package,
  ShoppingCart,
  TrendingUp,
  X,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";

import { DashboardLayout, NavSection } from "../../layouts/DashboardLayout";
import {
  approvalsApi,
  businessApi,
  extractErrorMessage,
  financeApi,
  inventoryApi,
  salesApi,
} from "../../services/apiClient";
import { useAuthStore } from "../../stores/authStore";
import type {
  BusinessDetail,
  FinancialReportSummary,
  Product,
  Sale,
} from "../../types/api";
import { formatDateTimeIST, formatINR } from "../../utils/format";
import { AIAssistantPage } from "../ai-assistant/AIAssistantPage";
import { ApprovalsPage } from "../approvals/ApprovalsPage";
import { BillingPage } from "../billing/BillingPage";
import { CustomersPage } from "../customers/CustomersPage";
import { FinancePage } from "../finance/FinancePage";
import { InventoryPage } from "../inventory/InventoryPage";
import { SalesPage } from "../sales/SalesPage";
import { SuppliersPage } from "../suppliers/SuppliersPage";

function isSameISTDate(iso: string, now: Date): boolean {
  const fmt = (d: Date) =>
    d.toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
  return fmt(new Date(iso)) === fmt(now);
}

export function OverviewPage({
  initialSection = "overview",
}: {
  initialSection?: NavSection;
}) {
  const { activeBusinessId, setBusinesses } = useAuthStore();
  const [activeSection, setActiveSection] = useState<NavSection>(initialSection);
  const [business, setBusiness] = useState<BusinessDetail | null>(null);
  const [products, setProducts] = useState<Product[]>([]);
  const [recentSales, setRecentSales] = useState<Sale[]>([]);
  const [report, setReport] = useState<FinancialReportSummary | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [aiDrawerOpen, setAiDrawerOpen] = useState(false);
  const [pendingApprovalsCount, setPendingApprovalsCount] = useState(0);

  const refreshPendingApprovals = useCallback(async () => {
    if (!activeBusinessId) {
      setPendingApprovalsCount(0);
      return;
    }
    try {
      const pending = await approvalsApi.list("pending");
      setPendingApprovalsCount(pending.length);
    } catch {
      // Ignore if unavailable
    }
  }, [activeBusinessId]);

  useEffect(() => {
    refreshPendingApprovals();
  }, [refreshPendingApprovals]);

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
        const [detail, prods, sales, summary] = await Promise.all([
          businessApi.getDetail(activeBusinessId!),
          inventoryApi.listProducts(),
          salesApi.list(10),
          financeApi.getReportSummary(),
        ]);
        if (!cancelled) {
          setBusiness(detail);
          setProducts(prods);
          setRecentSales(sales);
          setReport(summary);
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
    if (activeSection === "billing") return <BillingPage />;
    if (activeSection === "finance") return <FinancePage />;
    if (activeSection === "customers") return <CustomersPage />;
    if (activeSection === "suppliers") return <SuppliersPage />;

    if (activeSection === "ai-assistant")
      return (
        <AIAssistantPage
          onApprovalChanged={refreshPendingApprovals}
          onOpenApprovals={() => setActiveSection("approvals")}
        />
      );
    if (activeSection === "approvals")
      return <ApprovalsPage onApprovalsChanged={refreshPendingApprovals} />;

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
                : "Operations & Finance Dashboard"}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setAiDrawerOpen(true)}
              className="inline-flex items-center gap-2 rounded-lg border border-brand-200 bg-brand-50 px-3.5 py-2 text-sm font-semibold text-brand-700 hover:bg-brand-100"
            >
              <Bot className="h-4 w-4" />
              Ask AI
            </button>
            <button
              type="button"
              onClick={() => setActiveSection("billing")}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            >
              <FileText className="h-4 w-4" />
              New Tax Invoice
            </button>
            <button
              type="button"
              onClick={() => setActiveSection("sales")}
              className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
            >
              <ShoppingCart className="h-4 w-4" />
              Open Quick POS
            </button>
          </div>
        </div>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        )}

        {loading ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3, 4, 5, 6].map((i) => (
              <div
                key={i}
                className="h-28 animate-pulse rounded-xl border border-slate-200 bg-white"
              />
            ))}
          </div>
        ) : (
          <>
            {/* KPI Summary Cards */}
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                  <IndianRupee className="h-4 w-4 text-emerald-600" />
                  Today&apos;s POS Sales
                </div>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {formatINR(kpis.todaysSales)}
                </p>
                <p className="mt-1 text-xs text-slate-500">IST (Asia/Kolkata)</p>
              </div>

              <button
                type="button"
                onClick={() => setActiveSection("finance")}
                className="rounded-xl border border-slate-200 bg-white p-5 text-left shadow-sm transition hover:border-brand-500"
              >
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                  <FileText className="h-4 w-4 text-blue-600" />
                  Outstanding Receivables
                </div>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {formatINR(report?.receivables.total_outstanding ?? 0)}
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  {report?.receivables.open_invoices_count ?? 0} open invoice(s)
                </p>
              </button>

              <button
                type="button"
                onClick={() => setActiveSection("finance")}
                className="rounded-xl border border-slate-200 bg-white p-5 text-left shadow-sm transition hover:border-brand-500"
              >
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                  <TrendingUp className="h-4 w-4 text-brand-600" />
                  Net Profit (Ledger)
                </div>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {formatINR(report?.profit_and_loss.net_profit ?? 0)}
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  Expenses: {formatINR(report?.profit_and_loss.total_expenses ?? 0)}
                </p>
              </button>

              <button
                type="button"
                onClick={() => setActiveSection("inventory")}
                className="rounded-xl border border-slate-200 bg-white p-5 text-left shadow-sm transition hover:border-brand-500"
              >
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                  <Package className="h-4 w-4 text-indigo-600" />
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
                <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Net GST Liability
                </div>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {formatINR(report?.gst_summary.net_gst_liability ?? 0)}
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  Role: {business?.role ?? "—"} · {business?.currency ?? "INR"}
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
      pendingApprovalsCount={pendingApprovalsCount}
    >
      {renderContent()}

      {aiDrawerOpen && (
        <div className="fixed inset-0 z-40 flex justify-end bg-slate-900/40">
          <div className="flex h-full w-full max-w-xl flex-col bg-slate-50 p-4 shadow-2xl sm:p-5">
            <div className="mb-2 flex justify-end">
              <button
                type="button"
                onClick={() => setAiDrawerOpen(false)}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100"
              >
                <X className="h-4 w-4" />
                Close
              </button>
            </div>
            <div className="min-h-0 flex-1">
              <AIAssistantPage
                compact
                onApprovalChanged={refreshPendingApprovals}
                onOpenApprovals={() => {
                  setAiDrawerOpen(false);
                  setActiveSection("approvals");
                }}
              />
            </div>
          </div>
        </div>
      )}
    </DashboardLayout>
  );
}
