import {
  AlertTriangle,
  ArrowUpRight,
  Bot,
  CalendarClock,
  CheckCircle2,
  FileText,
  Percent,
  ShoppingCart,
  Sparkles,
  Trash2,
  TrendingUp,
  Users,
  X,
} from "lucide-react";
import { lazy, Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import { ModalPortal } from "../../components/common/ModalPortal";
import {
  DashboardLayout,
  isSectionAllowedForRole,
  NavSection,
} from "../../layouts/DashboardLayout";
import {
  approvalsApi,
  businessApi,
  extractErrorMessage,
  financeApi,
  inventoryApi,
  salesApi,
} from "../../services/apiClient";
import { useAuthStore } from "../../stores/authStore";
import {
  getTabCache,
  isTabCacheFresh,
  useDashboardCacheStore,
} from "../../stores/dashboardCacheStore";
import type {
  BusinessDetail,
  FinancialReportSummary,
  Product,
  Sale,
} from "../../types/api";
import { formatDateTimeIST, formatINR, formatQty } from "../../utils/format";

const AIAssistantPage = lazy(() =>
  import("../ai-assistant/AIAssistantPage").then((m) => ({
    default: m.AIAssistantPage,
  }))
);
const ApprovalsPage = lazy(() =>
  import("../approvals/ApprovalsPage").then((m) => ({
    default: m.ApprovalsPage,
  }))
);
const BillingPage = lazy(() =>
  import("../billing/BillingPage").then((m) => ({ default: m.BillingPage }))
);
const CustomersPage = lazy(() =>
  import("../customers/CustomersPage").then((m) => ({
    default: m.CustomersPage,
  }))
);
const FinancePage = lazy(() =>
  import("../finance/FinancePage").then((m) => ({ default: m.FinancePage }))
);
const InventoryPage = lazy(() =>
  import("../inventory/InventoryPage").then((m) => ({
    default: m.InventoryPage,
  }))
);
const SalesPage = lazy(() =>
  import("../sales/SalesPage").then((m) => ({ default: m.SalesPage }))
);
const SuppliersPage = lazy(() =>
  import("../suppliers/SuppliersPage").then((m) => ({
    default: m.SuppliersPage,
  }))
);
const StoreSettingsPage = lazy(() =>
  import("../settings/StoreSettingsPage").then((m) => ({
    default: m.StoreSettingsPage,
  }))
);

function SectionSkeleton() {
  return (
    <div className="space-y-4">
      <div className="h-8 w-56 animate-pulse rounded-xl bg-[#FFF4E0]" />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {[1, 2, 3].map((i) => (
          <div
            key={i}
            className="h-32 animate-pulse rounded-3xl border border-[#24123A]/10 bg-white"
          />
        ))}
      </div>
      <div className="h-64 animate-pulse rounded-3xl border border-[#24123A]/10 bg-white" />
    </div>
  );
}

function isSameISTDate(iso: string, now: Date): boolean {
  const fmt = (d: Date) =>
    d.toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
  return fmt(new Date(iso)) === fmt(now);
}

const VALID_URL_SECTIONS: ReadonlySet<string> = new Set([
  "overview",
  "inventory",
  "sales",
  "billing",
  "finance",
  "customers",
  "suppliers",
  "ai-assistant",
  "approvals",
  "settings",
]);

function parseSectionFromPath(
  pathname: string,
  fallback: NavSection
): NavSection {
  if (pathname === "/approvals" || pathname === "/approvals/") {
    return "approvals";
  }
  const normalized = pathname.replace(/\/+$/, "");
  if (normalized === "/dashboard" || normalized === "") {
    return fallback;
  }
  if (normalized.startsWith("/dashboard/")) {
    const sub = normalized.slice("/dashboard/".length).split("/")[0];
    if (VALID_URL_SECTIONS.has(sub)) {
      return sub as NavSection;
    }
  }
  return fallback;
}

export function OverviewPage({
  initialSection = "overview",
}: {
  initialSection?: NavSection;
}) {
  const { activeBusinessId, businesses, setBusinesses } = useAuthStore();
  const activeBusiness = businesses.find((b) => b.id === activeBusinessId) ?? null;
  const isCashier = activeBusiness?.role === "cashier";
  const location = useLocation();
  const navigate = useNavigate();

  const setTabCache = useDashboardCacheStore((s) => s.setTabCache);
  const initialOverview = getTabCache(activeBusinessId, "overview");

  const rawSection = parseSectionFromPath(location.pathname, initialSection);
  const activeSection: NavSection =
    isCashier && !isSectionAllowedForRole(rawSection, activeBusiness?.role)
      ? "sales"
      : rawSection;

  const setActiveSection = useCallback(
    (section: NavSection) => {
      if (isCashier && !isSectionAllowedForRole(section, activeBusiness?.role)) {
        navigate("/dashboard/sales", { replace: true });
        return;
      }
      navigate(section === "overview" ? "/dashboard" : `/dashboard/${section}`);
    },
    [isCashier, activeBusiness?.role, navigate]
  );

  useEffect(() => {
    if (isCashier && !isSectionAllowedForRole(rawSection, activeBusiness?.role)) {
      navigate("/dashboard/sales", { replace: true });
    }
  }, [isCashier, rawSection, activeBusiness?.role, navigate]);
  const [business, setBusiness] = useState<BusinessDetail | null>(
    initialOverview?.business ?? null
  );
  const [products, setProducts] = useState<Product[]>(
    initialOverview?.products ?? []
  );
  const [recentSales, setRecentSales] = useState<Sale[]>(
    initialOverview?.recentSales ?? []
  );
  const [report, setReport] = useState<FinancialReportSummary | null>(
    initialOverview?.report ?? null
  );
  const [loading, setLoading] = useState(!initialOverview);
  const [error, setError] = useState<string | null>(null);
  const [aiDrawerOpen, setAiDrawerOpen] = useState(false);
  const [queuedAiPrompt, setQueuedAiPrompt] = useState<string | null>(null);
  const [pendingApprovalsCount, setPendingApprovalsCount] = useState(
    initialOverview?.pendingApprovalsCount ?? 0
  );
  const [actionMsg, setActionMsg] = useState<string | null>(null);
  const [busyProductId, setBusyProductId] = useState<string | null>(null);

  const refreshPendingApprovals = useCallback(async () => {
    if (!activeBusinessId || isCashier) {
      setPendingApprovalsCount(0);
      return;
    }
    try {
      const pending = await approvalsApi.list("pending");
      setPendingApprovalsCount(pending.length);
    } catch {
      // Ignore if unavailable
    }
  }, [activeBusinessId, isCashier]);

  useEffect(() => {
    refreshPendingApprovals();
  }, [refreshPendingApprovals]);

  useEffect(() => {
    if (businesses.length > 0) return;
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
  }, [businesses.length, setBusinesses]);

  useEffect(() => {
    if (!activeBusinessId || activeSection !== "overview" || isCashier) {
      return;
    }
    const cached = getTabCache(activeBusinessId, "overview");
    if (cached) {
      setBusiness(cached.business);
      setProducts(cached.products);
      setRecentSales(cached.recentSales);
      setReport(cached.report);
      setLoading(false);
      if (isTabCacheFresh(activeBusinessId, "overview", 15000)) {
        return;
      }
    } else {
      setLoading(true);
    }
    let cancelled = false;
    async function loadOverview() {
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
          setTabCache(activeBusinessId!, "overview", {
            business: detail,
            products: prods,
            recentSales: sales,
            report: summary,
          });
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
  }, [activeBusinessId, activeSection, isCashier, setTabCache]);

  const kpis = useMemo(() => {
    const now = new Date();
    const todaysCompleted = recentSales.filter(
      (s) => s.status === "completed" && isSameISTDate(s.created_at, now)
    );
    const todaysTotal = todaysCompleted.reduce(
      (acc, s) => acc + Number(s.total_amount),
      0
    );
    const lowStockItems = products.filter((p) => p.is_low_stock);

    return {
      todaysSales: todaysTotal,
      todaysBillsCount: todaysCompleted.length,
      totalProducts: products.length,
      lowStockCount: lowStockItems.length,
    };
  }, [products, recentSales]);

  const shelfHighlightItems = useMemo(() => {
    const lowFirst = [...products].sort((a, b) => {
      if (a.is_low_stock !== b.is_low_stock) return a.is_low_stock ? -1 : 1;
      return Number(a.current_stock) - Number(b.current_stock);
    });
    return lowFirst.slice(0, 5);
  }, [products]);

  const expiringItems = useMemo(() => {
    return products
      .filter((p) => p.is_expired || p.is_expiring_soon)
      .sort(
        (a, b) => (a.days_to_expiry ?? 999) - (b.days_to_expiry ?? 999)
      );
  }, [products]);

  const refreshOverviewProducts = async () => {
    if (!activeBusinessId) return;
    const prods = await inventoryApi.listProducts();
    setProducts(prods);
    const current = getTabCache(activeBusinessId, "overview");
    if (current) {
      setTabCache(activeBusinessId, "overview", { ...current, products: prods });
    }
  };

  const handleApplyClearanceDiscount = async (item: Product) => {
    setBusyProductId(item.id);
    setError(null);
    setActionMsg(null);
    try {
      const discountedPrice = Math.max(
        1,
        Math.round(Number(item.selling_price) * 0.8 * 100) / 100
      ).toFixed(2);
      await inventoryApi.updateProduct(item.id, {
        selling_price: discountedPrice,
      });
      await refreshOverviewProducts();
      setActionMsg(
        `Applied 20% clearance discount to ${item.name} (new price: ${formatINR(
          discountedPrice
        )}).`
      );
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusyProductId(null);
    }
  };

  const handleQuickWriteOff = async (item: Product) => {
    const stockNum = Number(item.current_stock) || 0;
    if (stockNum <= 0) return;
    const writeOffQty = Math.min(1, stockNum).toFixed(3);
    setBusyProductId(item.id);
    setError(null);
    setActionMsg(null);
    try {
      const res = await inventoryApi.writeOff({
        product_id: item.id,
        quantity: writeOffQty,
        reason: item.is_expired ? "expired" : "damaged",
        notes: "Quick expiry write-off from Dashboard",
      });
      await refreshOverviewProducts();
      setActionMsg(
        `Wrote off ${Number(writeOffQty)} ${item.unit_symbol} of ${item.name} (${formatINR(
          res.loss_amount
        )} logged to Expenses).`
      );
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusyProductId(null);
    }
  };

  const openAiWithPrompt = (prompt: string) => {
    setQueuedAiPrompt(prompt);
    setActiveSection("ai-assistant");
  };

  const renderContent = () => {
    if (activeSection === "inventory") {
      return (
        <Suspense fallback={<SectionSkeleton />}>
          <InventoryPage />
        </Suspense>
      );
    }
    if (activeSection === "sales") {
      return (
        <Suspense fallback={<SectionSkeleton />}>
          <SalesPage />
        </Suspense>
      );
    }
    if (activeSection === "billing") {
      return (
        <Suspense fallback={<SectionSkeleton />}>
          <BillingPage />
        </Suspense>
      );
    }
    if (activeSection === "finance") {
      return (
        <Suspense fallback={<SectionSkeleton />}>
          <FinancePage />
        </Suspense>
      );
    }
    if (activeSection === "customers") {
      return (
        <Suspense fallback={<SectionSkeleton />}>
          <CustomersPage />
        </Suspense>
      );
    }
    if (activeSection === "suppliers") {
      return (
        <Suspense fallback={<SectionSkeleton />}>
          <SuppliersPage />
        </Suspense>
      );
    }

    if (activeSection === "ai-assistant") {
      return (
        <Suspense fallback={<SectionSkeleton />}>
          <AIAssistantPage
            initialPrompt={queuedAiPrompt}
            onInitialPromptConsumed={() => setQueuedAiPrompt(null)}
            onApprovalChanged={refreshPendingApprovals}
            onOpenApprovals={() => setActiveSection("approvals")}
          />
        </Suspense>
      );
    }
    if (activeSection === "approvals") {
      return (
        <Suspense fallback={<SectionSkeleton />}>
          <ApprovalsPage onApprovalsChanged={refreshPendingApprovals} />
        </Suspense>
      );
    }
    if (activeSection === "settings") {
      return (
        <Suspense fallback={<SectionSkeleton />}>
          <StoreSettingsPage />
        </Suspense>
      );
    }

    return (
      <div className="space-y-6">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div className="min-w-0">
            <h2 className="text-xl font-extrabold tracking-tight text-[#24123A] sm:text-2xl">
              Business Overview
            </h2>
            <p className="mt-0.5 truncate text-sm text-slate-600">
              {business
                ? `${business.name} · ${business.business_type} · GSTIN: ${
                    business.gstin ?? "Not set"
                  }`
                : "Operations, GST Billing & AI Store Copilot"}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2 sm:flex-nowrap">
            <button
              type="button"
              onClick={() => setAiDrawerOpen(true)}
              className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-xl border border-[#24123A]/15 bg-white px-3 py-2 text-sm font-bold text-[#24123A] shadow-sm transition hover:bg-[#FFF4E0]"
            >
              <Bot className="h-4 w-4 text-[#1F7A5A]" />
              Ask AI
            </button>
            <button
              type="button"
              onClick={() => setActiveSection("billing")}
              className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-xl border border-[#24123A]/15 bg-white px-3 py-2 text-sm font-bold text-[#24123A] shadow-sm transition hover:bg-[#FFF4E0]"
            >
              <FileText className="h-4 w-4" />
              New Tax Invoice
            </button>
            <button
              type="button"
              onClick={() => setActiveSection("sales")}
              className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-xl bg-[#24123A] px-3.5 py-2 text-sm font-bold text-white shadow-sm transition hover:bg-[#3A2159]"
            >
              <ShoppingCart className="h-4 w-4 text-[#FFD76A]" />
              Open Quick POS
            </button>
          </div>
        </div>

        {error && (
          <div className="rounded-2xl border border-[#FF5C8A]/40 bg-[#FF5C8A]/10 px-4 py-3 text-sm font-medium text-[#9F1239]">
            {error}
          </div>
        )}
        {actionMsg && (
          <div className="flex items-center gap-2 rounded-2xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-semibold text-emerald-800">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            {actionMsg}
          </div>
        )}

        {loading ? (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[1, 2, 3, 4].map((i) => (
              <div
                key={i}
                className="h-32 animate-pulse rounded-3xl border border-[#24123A]/10 bg-white"
              />
            ))}
          </div>
        ) : (
          <>
            {/* Top 4 KPI Cards */}
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <div className="rounded-3xl border border-[#24123A]/10 bg-white p-5 shadow-sm">
                <div className="flex items-center justify-between text-xs font-bold uppercase tracking-wider text-slate-500">
                  <span>Today&apos;s Sales</span>
                  <TrendingUp className="h-4 w-4 text-[#1F7A5A]" />
                </div>
                <p className="mt-2 text-2xl font-extrabold tabular-nums text-[#24123A]">
                  {formatINR(kpis.todaysSales)}
                </p>
                <p className="mt-1 text-xs font-medium text-[#1F7A5A]">
                  {kpis.todaysBillsCount} bill(s) completed today (IST)
                </p>
              </div>

              <button
                type="button"
                onClick={() => setActiveSection("finance")}
                className="rounded-3xl border border-[#24123A]/10 bg-white p-5 text-left shadow-sm transition hover:border-[#24123A]/30"
              >
                <div className="flex items-center justify-between text-xs font-bold uppercase tracking-wider text-slate-500">
                  <span>Receivables</span>
                  <Users className="h-4 w-4 text-[#2457FF]" />
                </div>
                <p className="mt-2 text-2xl font-extrabold tabular-nums text-[#24123A]">
                  {formatINR(report?.receivables.total_outstanding ?? 0)}
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  {report?.receivables.open_invoices_count ?? 0} open invoice(s) · Net Profit{" "}
                  {formatINR(report?.profit_and_loss.net_profit ?? 0)}
                </p>
              </button>

              <button
                type="button"
                onClick={() => setActiveSection("inventory")}
                className="rounded-3xl border border-[#24123A]/10 bg-white p-5 text-left shadow-sm transition hover:border-[#FF5C8A]/60"
              >
                <div className="flex items-center justify-between text-xs font-bold uppercase tracking-wider text-slate-500">
                  <span>Low-Stock Items</span>
                  <AlertTriangle className="h-4 w-4 text-[#FF5C8A]" />
                </div>
                <p className="mt-2 text-2xl font-extrabold tabular-nums text-[#24123A]">
                  {kpis.lowStockCount} SKUs
                </p>
                <p className="mt-1 inline-flex items-center gap-1 text-xs font-bold text-[#9F1239]">
                  {kpis.totalProducts} total products · Inspect shelf stock{" "}
                  <ArrowUpRight className="h-3 w-3" />
                </p>
              </button>

              <button
                type="button"
                onClick={() => setActiveSection("approvals")}
                className="rounded-3xl border border-[#24123A]/10 bg-[#FFF4E0] p-5 text-left shadow-sm transition hover:bg-[#FFE9C4]"
              >
                <div className="flex items-center justify-between text-xs font-bold uppercase tracking-wider text-[#24123A]/70">
                  <span>AI Approval Queue</span>
                  <Sparkles className="h-4 w-4 text-[#24123A]" />
                </div>
                <p className="mt-2 text-2xl font-extrabold tabular-nums text-[#24123A]">
                  {pendingApprovalsCount} Waiting
                </p>
                <p className="mt-1 inline-flex items-center gap-1 text-xs font-bold text-[#24123A] underline">
                  Net GST: {formatINR(report?.gst_summary.net_gst_liability ?? 0)}{" "}
                  <ArrowUpRight className="h-3 w-3" />
                </p>
              </button>
            </div>

            {/* 2-Column Split: Shelves Needing Attention + Expiring Soon + Multi-Agent AI Store Manager */}
            <div className="grid gap-6 lg:grid-cols-12">
              <div className="space-y-6 lg:col-span-7">
                <section className="rounded-3xl border border-[#24123A]/10 bg-white p-6 shadow-sm">
                  <div className="flex items-center justify-between">
                    <div>
                      <h3 className="text-base font-extrabold text-[#24123A]">
                        Shelves Needing Attention
                      </h3>
                      <p className="text-xs text-slate-500">
                        Live inventory sorted by low-stock alert status
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => setActiveSection("inventory")}
                      className="text-xs font-bold text-[#24123A] hover:underline"
                    >
                      All stock →
                    </button>
                  </div>

                  {shelfHighlightItems.length === 0 ? (
                    <div className="py-10 text-center text-sm text-slate-500">
                      No products in catalog yet. Add products in Inventory to track stock levels.
                    </div>
                  ) : (
                    <div className="mt-4 divide-y divide-slate-100">
                      {shelfHighlightItems.map((item) => (
                        <div
                          key={item.id}
                          className="flex items-center justify-between gap-4 py-3.5"
                        >
                          <div className="min-w-0">
                            <p className="truncate text-sm font-bold text-[#24123A]">
                              {item.name}
                            </p>
                            <p className="text-xs text-slate-500">
                              SKU: {item.sku} · Reorder at{" "}
                              {formatQty(item.reorder_level)} {item.unit_symbol}
                            </p>
                          </div>
                          <div className="flex shrink-0 items-center gap-3">
                            <span
                              className={`rounded-full px-2.5 py-1 text-xs font-bold tabular-nums ${
                                item.is_low_stock
                                  ? "bg-[#FF5C8A]/15 text-[#9F1239]"
                                  : "bg-[#2EC4A6]/15 text-[#147A65]"
                              }`}
                            >
                              {formatQty(item.current_stock)} {item.unit_symbol}
                            </span>
                            <button
                              type="button"
                              onClick={() => setActiveSection("inventory")}
                              className="rounded-xl border border-slate-200 px-2.5 py-1 text-xs font-bold text-[#24123A] hover:bg-[#FFF4E0]"
                            >
                              Manage
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </section>

                {/* Expiring Soon (≤ 15 days) Card */}
                <section className="rounded-3xl border border-amber-200 bg-white p-6 shadow-sm">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2.5">
                      <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-100 text-amber-900">
                        <CalendarClock className="h-4 w-4" />
                      </span>
                      <div>
                        <h3 className="text-base font-extrabold text-[#24123A]">
                          Expiring Soon ({expiringItems.length})
                        </h3>
                        <p className="text-xs text-slate-500">
                          Items expired or expiring within 15 days
                        </p>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => setActiveSection("inventory")}
                      className="text-xs font-bold text-[#24123A] hover:underline"
                    >
                      Open Inventory →
                    </button>
                  </div>

                  {expiringItems.length === 0 ? (
                    <div className="py-6 text-center text-xs text-slate-500">
                      No products expiring within the next 15 days.
                    </div>
                  ) : (
                    <div className="mt-4 divide-y divide-slate-100">
                      {expiringItems.slice(0, 4).map((item) => (
                        <div
                          key={item.id}
                          className="flex flex-col gap-2.5 py-3 sm:flex-row sm:items-center sm:justify-between"
                        >
                          <div className="min-w-0">
                            <div className="flex flex-wrap items-center gap-2">
                              <p className="truncate text-sm font-bold text-[#24123A]">
                                {item.name}
                              </p>
                              <span
                                className={`rounded-full px-2 py-0.5 text-[11px] font-bold ${
                                  item.is_expired
                                    ? "bg-red-50 text-red-700"
                                    : "bg-amber-100 text-amber-900"
                                }`}
                              >
                                {item.is_expired
                                  ? `Expired ${Math.abs(
                                      item.days_to_expiry ?? 0
                                    )}d ago`
                                  : `Expires in ${item.days_to_expiry ?? 0}d`}
                              </span>
                            </div>
                            <p className="mt-0.5 text-xs text-slate-500">
                              {item.batch_number
                                ? `Batch ${item.batch_number} · `
                                : ""}
                              Stock: {formatQty(item.current_stock)}{" "}
                              {item.unit_symbol} · Price:{" "}
                              {formatINR(item.selling_price)}
                            </p>
                          </div>

                          <div className="flex shrink-0 flex-wrap items-center gap-1.5">
                            <button
                              type="button"
                              disabled={busyProductId === item.id}
                              onClick={() => handleApplyClearanceDiscount(item)}
                              className="inline-flex items-center gap-1 rounded-xl bg-[#FFD76A] px-2.5 py-1.5 text-xs font-bold text-[#24123A] transition hover:bg-[#FFC93C] disabled:opacity-50"
                            >
                              <Percent className="h-3 w-3" />
                              Apply Clearance Discount
                            </button>
                            <button
                              type="button"
                              disabled={
                                busyProductId === item.id ||
                                Number(item.current_stock) <= 0
                              }
                              onClick={() => handleQuickWriteOff(item)}
                              className="inline-flex items-center gap-1 rounded-xl border border-red-200 bg-red-50 px-2.5 py-1.5 text-xs font-bold text-red-700 transition hover:bg-red-100 disabled:opacity-50"
                            >
                              <Trash2 className="h-3 w-3" />
                              Write Off
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </section>
              </div>

              <section className="flex flex-col justify-between rounded-3xl bg-[#24123A] p-6 text-white shadow-lg lg:col-span-5">
                <div>
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1 text-xs font-semibold text-[#FFD76A]">
                    <Bot className="h-3.5 w-3.5" /> Multi-Agent Store Manager
                  </span>
                  <h3 className="mt-4 text-xl font-extrabold leading-snug">
                    Ask your shop anything in plain language.
                  </h3>
                  <p className="mt-2 text-sm text-white/80">
                    Your AI agents check stock, GST bills, and customer dues—and always wait for
                    your approval before placing supplier orders.
                  </p>

                  <div className="mt-5 space-y-2">
                    {[
                      "What is running low right now?",
                      "What should I discount or clear today?",
                      "Check low stock and propose a purchase order",
                      "Who has unpaid invoices?",
                    ].map((prompt) => (
                      <button
                        key={prompt}
                        type="button"
                        onClick={() => openAiWithPrompt(prompt)}
                        className="flex w-full items-center justify-between rounded-2xl border border-white/15 bg-white/5 px-4 py-2.5 text-left text-xs font-semibold transition hover:bg-white/15"
                      >
                        <span>{prompt}</span>
                        <ArrowUpRight className="h-4 w-4 shrink-0 text-[#FFD76A]" />
                      </button>
                    ))}
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => setActiveSection("ai-assistant")}
                  className="mt-6 w-full rounded-xl bg-[#FFD76A] py-3 text-center text-sm font-bold text-[#24123A] transition hover:bg-[#FFC93C]"
                >
                  Open AI Business Assistant
                </button>
              </section>
            </div>

            {/* Recent Sales List */}
            <div className="overflow-hidden rounded-3xl border border-[#24123A]/10 bg-white shadow-sm">
              <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
                <h3 className="text-base font-extrabold text-[#24123A]">
                  Recent Sales
                </h3>
                <button
                  type="button"
                  onClick={() => setActiveSection("sales")}
                  className="text-xs font-bold text-[#24123A] hover:underline"
                >
                  View all in POS →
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
                      className="flex items-center justify-between px-6 py-3.5 text-sm hover:bg-[#FFFDF7]"
                    >
                      <div>
                        <p className="font-mono text-xs font-bold text-[#24123A]">
                          {sale.sale_number} ·{" "}
                          <span className="font-sans font-medium text-slate-600">
                            {sale.customer_name ?? "Walk-in Customer"}
                          </span>
                        </p>
                        <p className="text-xs text-slate-400">
                          {formatDateTimeIST(sale.created_at)} ·{" "}
                          {sale.payment_method.toUpperCase()}
                        </p>
                      </div>
                      <div className="text-right">
                        <p className="font-extrabold tabular-nums text-[#24123A]">
                          {formatINR(sale.total_amount)}
                        </p>
                        <span
                          className={`text-[11px] font-bold capitalize ${
                            sale.status === "refunded"
                              ? "text-[#9F1239]"
                              : "text-[#147A65]"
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
      lowStockCount={kpis.lowStockCount}
    >
      {renderContent()}

      {aiDrawerOpen && (
        <ModalPortal>
          <div className="fixed inset-0 z-[100] !m-0 flex justify-end bg-slate-900/50 backdrop-blur-[2px]">
            <div className="relative z-[101] flex h-full w-full max-w-xl flex-col bg-[#FFFDF7] p-4 shadow-2xl sm:p-5">
            <div className="mb-2 flex justify-end">
              <button
                type="button"
                onClick={() => setAiDrawerOpen(false)}
                className="inline-flex items-center gap-1 rounded-xl border border-[#24123A]/15 bg-white px-3 py-1.5 text-xs font-bold text-[#24123A] hover:bg-[#FFF4E0]"
              >
                <X className="h-4 w-4" />
                Close
              </button>
            </div>
            <div className="min-h-0 flex-1">
              <Suspense fallback={<SectionSkeleton />}>
                <AIAssistantPage
                  compact
                  onApprovalChanged={refreshPendingApprovals}
                  onOpenApprovals={() => {
                    setAiDrawerOpen(false);
                    setActiveSection("approvals");
                  }}
                />
              </Suspense>
            </div>
          </div>
        </div>
        </ModalPortal>
      )}
    </DashboardLayout>
  );
}
