import {
  Bell,
  Bot,
  Boxes,
  FileText,
  IndianRupee,
  LayoutDashboard,
  LogOut,
  Menu,
  Plus,
  Settings,
  ShieldCheck,
  ShoppingCart,
  Truck,
  Users,
  X,
} from "lucide-react";
import { ReactNode, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { WorkspaceSwitcher } from "../components/common/WorkspaceSwitcher";
import { useAuthStore } from "../stores/authStore";
import type { MembershipRole } from "../types/api";

export type NavSection =
  | "overview"
  | "inventory"
  | "sales"
  | "billing"
  | "finance"
  | "customers"
  | "suppliers"
  | "ai-assistant"
  | "approvals"
  | "settings";

export const CASHIER_ALLOWED_SECTIONS: NavSection[] = [
  "sales",
  "inventory",
  "customers",
  "ai-assistant",
];

export function isSectionAllowedForRole(
  section: NavSection,
  role?: MembershipRole | null
): boolean {
  if (role === "cashier") {
    return CASHIER_ALLOWED_SECTIONS.includes(section);
  }
  return true;
}

interface NavItem {
  id: NavSection;
  label: string;
  shortLabel?: string;
  icon: typeof LayoutDashboard;
}

const NAV_ITEMS: NavItem[] = [
  { id: "overview", label: "Dashboard", shortLabel: "Dashboard", icon: LayoutDashboard },
  { id: "sales", label: "Quick POS", shortLabel: "POS", icon: ShoppingCart },
  { id: "inventory", label: "Inventory", shortLabel: "Stock", icon: Boxes },
  { id: "billing", label: "GST Billing", icon: FileText },
  { id: "finance", label: "Finance & Ledger", icon: IndianRupee },
  { id: "customers", label: "Customers", icon: Users },
  { id: "suppliers", label: "Suppliers & POs", icon: Truck },
  { id: "ai-assistant", label: "AI Assistant", shortLabel: "AI", icon: Bot },
  { id: "approvals", label: "Approvals", shortLabel: "Approvals", icon: ShieldCheck },
  { id: "settings", label: "Store Settings", shortLabel: "Settings", icon: Settings },
];

const MOBILE_DOCK_IDS: NavSection[] = [
  "overview",
  "sales",
  "inventory",
  "ai-assistant",
  "approvals",
];

interface DashboardLayoutProps {
  activeSection: NavSection;
  onSelectSection: (section: NavSection) => void;
  pendingApprovalsCount?: number;
  lowStockCount?: number;
  children: ReactNode;
}

export function DashboardLayout({
  activeSection,
  onSelectSection,
  pendingApprovalsCount = 0,
  lowStockCount = 0,
  children,
}: DashboardLayoutProps) {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const navigate = useNavigate();
  const { user, businesses, activeBusinessId, logout } = useAuthStore();
  const activeBusiness = businesses.find((b) => b.id === activeBusinessId);
  const isCashier = activeBusiness?.role === "cashier";

  const visibleNavItems = isCashier
    ? NAV_ITEMS.filter((item) => isSectionAllowedForRole(item.id, activeBusiness?.role))
    : NAV_ITEMS;

  const visibleMobileDockIds = isCashier
    ? (["sales", "inventory", "customers", "ai-assistant"] as NavSection[])
    : MOBILE_DOCK_IDS;

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  const getBadge = (id: NavSection): number => {
    if (id === "approvals") return pendingApprovalsCount;
    if (id === "inventory") return lowStockCount;
    return 0;
  };

  const activeNav = NAV_ITEMS.find((n) => n.id === activeSection);

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between border-r border-[#24123A]/10 bg-[#FFF4E0] p-5">
      <div className="flex min-h-0 flex-1 flex-col">
        <div className="flex shrink-0 items-center justify-between px-1">
          <Link to="/" className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#24123A] text-sm font-extrabold text-[#FFD76A] shadow-sm">
              EB
            </span>
            <div>
              <h1 className="text-base font-extrabold leading-tight tracking-tight text-[#24123A]">
                EasyBiz <span className="text-[#1F7A5A]">AI</span>
              </h1>
              <p className="text-[11px] font-medium text-slate-500">
                Store Operating System
              </p>
            </div>
          </Link>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            className="rounded-lg p-1 text-slate-500 hover:bg-white lg:hidden"
            aria-label="Close navigation"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="mt-5 shrink-0">
          <WorkspaceSwitcher />
        </div>

        <nav
          className="mt-6 min-h-0 flex-1 space-y-1.5 overflow-y-auto pr-1"
          aria-label="Main workspace navigation"
        >
          {visibleNavItems.map((item) => {
            const Icon = item.icon;
            const isActive = activeSection === item.id;
            const badge = getBadge(item.id);
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onSelectSection(item.id);
                  setSidebarOpen(false);
                }}
                className={`flex w-full items-center justify-between rounded-xl px-3.5 py-2.5 text-sm font-semibold transition ${
                  isActive
                    ? "bg-[#24123A] text-white shadow-sm"
                    : "text-[#24123A]/80 hover:bg-[#FFD76A]/35 hover:text-[#24123A]"
                }`}
              >
                <span className="flex items-center gap-3">
                  <Icon className="h-4 w-4 shrink-0" />
                  {item.label}
                </span>
                {badge > 0 && (
                  <span
                    className={`rounded-full px-2 py-0.5 text-xs font-bold tabular-nums ${
                      isActive
                        ? "bg-[#FFD76A] text-[#24123A]"
                        : "bg-[#FF5C8A]/15 text-[#9F1239]"
                    }`}
                  >
                    {badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </div>

      <div className="mt-4 shrink-0 border-t border-[#24123A]/10 pt-4">
        <div className="flex items-center justify-between gap-2 px-1">
          <div className="min-w-0">
            <p className="truncate text-xs font-bold text-[#24123A]">
              {user?.name ?? "Store Owner"}
            </p>
            <p className="truncate text-[11px] text-slate-500">
              {user?.email ?? ""}
            </p>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            title="Sign out"
            aria-label="Sign out"
            className="rounded-lg p-2 text-slate-500 transition hover:bg-white hover:text-[#9F1239]"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#FFFDF7] font-['Inter',sans-serif] text-[#24123A] antialiased selection:bg-[#FFD76A]">
      {/* Desktop fixed sidebar */}
      <aside className="hidden lg:sticky lg:top-0 lg:block lg:h-screen lg:w-64 lg:shrink-0">
        {sidebarContent}
      </aside>

      {/* Mobile drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-[100] !m-0 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-900/50 backdrop-blur-[2px]"
            onClick={() => setSidebarOpen(false)}
          />
          <aside className="relative z-[101] h-full w-72 max-w-full bg-[#FFFDF7]">
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main content */}
      <div className="flex min-w-0 flex-1 flex-col pb-24 lg:pb-0">
        <header className="sticky top-0 z-20 flex items-center justify-between gap-2 border-b border-[#24123A]/10 bg-[#FFFDF7] px-3 py-3 sm:px-8 sm:py-3.5">
          <div className="flex min-w-0 flex-1 items-center gap-2 sm:gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="shrink-0 rounded-xl p-1.5 text-[#24123A] hover:bg-[#FFF4E0] lg:hidden"
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0">
              <h1 className="truncate text-base font-extrabold tracking-tight text-[#24123A] sm:text-xl">
                {activeNav?.label ?? "Dashboard"}
              </h1>
              <p className="truncate text-[11px] text-slate-500 sm:text-xs">
                {activeBusiness
                  ? `${activeBusiness.name} · ${activeBusiness.role.toUpperCase()} · ${activeBusiness.timezone}`
                  : "No active business selected"}
              </p>
            </div>
          </div>

          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2.5">
            {isCashier && (
              <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2 py-1 text-[10px] font-extrabold text-emerald-800 sm:gap-1.5 sm:px-3 sm:text-xs">
                <ShieldCheck className="h-3 w-3 shrink-0 text-[#1F7A5A] sm:h-3.5 sm:w-3.5" />
                <span className="sm:hidden">Counter</span>
                <span className="hidden sm:inline">Counter Mode (Cashier)</span>
              </span>
            )}

            <button
              type="button"
              onClick={() => onSelectSection("sales")}
              className="inline-flex items-center gap-1 rounded-xl bg-[#FFD76A] px-2.5 py-1.5 text-xs font-bold text-[#24123A] shadow-sm transition hover:bg-[#FFC93C] sm:gap-1.5 sm:px-3.5 sm:py-2 sm:text-sm"
            >
              <Plus className="h-3.5 w-3.5 sm:h-4 sm:w-4" />
              <span className="whitespace-nowrap">New Bill</span>
            </button>

            {!isCashier && (
              <button
                type="button"
                onClick={() => onSelectSection("approvals")}
                aria-label="Pending approvals"
                className="relative rounded-xl border border-[#24123A]/10 bg-white p-2 text-[#24123A] transition hover:bg-[#FFF4E0]"
              >
                <Bell className="h-4 w-4" />
                {pendingApprovalsCount > 0 && (
                  <span className="absolute -right-1 -top-1 flex h-4 w-4 items-center justify-center rounded-full bg-[#FF5C8A] text-[10px] font-bold text-white">
                    {pendingApprovalsCount}
                  </span>
                )}
              </button>
            )}
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 p-3.5 sm:p-6 lg:p-8">
          {children}
        </main>
      </div>

      {/* Mobile bottom navigation dock */}
      <nav
        aria-label="Mobile workspace navigation"
        className="fixed bottom-0 left-0 right-0 z-30 flex items-center justify-around gap-1 border-t border-[#24123A]/10 bg-white px-1 pb-[max(0.5rem,env(safe-area-inset-bottom))] pt-1.5 lg:hidden"
      >
        {visibleMobileDockIds.map((id) => {
          const item = NAV_ITEMS.find((n) => n.id === id)!;
          const Icon = item.icon;
          const active = activeSection === id;
          const badge = getBadge(id);
          return (
            <button
              key={id}
              type="button"
              onClick={() => onSelectSection(id)}
              className={`relative flex min-w-0 flex-1 flex-col items-center gap-0.5 rounded-xl px-1.5 py-1.5 text-[11px] font-bold ${
                active ? "text-[#24123A]" : "text-slate-400"
              }`}
            >
              <Icon className={`h-5 w-5 shrink-0 ${active ? "text-[#1F7A5A]" : ""}`} />
              <span className="max-w-full truncate">{item.shortLabel ?? item.label}</span>
              {badge > 0 && (
                <span className="absolute right-2 top-1 h-2 w-2 rounded-full bg-[#FF5C8A]" />
              )}
            </button>
          );
        })}
      </nav>
    </div>
  );
}
