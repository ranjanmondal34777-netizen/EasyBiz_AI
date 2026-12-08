import {
  Bot,
  Boxes,
  FileText,
  IndianRupee,
  LayoutDashboard,
  LogOut,
  Menu,
  ShieldCheck,
  ShoppingCart,
  Truck,
  Users,
  X,
} from "lucide-react";
import { ReactNode, useState } from "react";
import { useNavigate } from "react-router-dom";

import { useAuthStore } from "../stores/authStore";
import { WorkspaceSwitcher } from "../components/common/WorkspaceSwitcher";

export type NavSection =
  | "overview"
  | "inventory"
  | "sales"
  | "billing"
  | "finance"
  | "customers"
  | "suppliers"
  | "ai-assistant"
  | "approvals";

interface NavItem {
  id: NavSection;
  label: string;
  icon: typeof LayoutDashboard;
  phaseBadge?: string;
}

const NAV_ITEMS: NavItem[] = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "inventory", label: "Inventory", icon: Boxes },
  { id: "sales", label: "Sales", icon: ShoppingCart },
  { id: "billing", label: "Billing", icon: FileText },
  { id: "finance", label: "Finance", icon: IndianRupee },
  { id: "customers", label: "Customers", icon: Users },
  { id: "suppliers", label: "Suppliers", icon: Truck },
  { id: "ai-assistant", label: "AI Assistant", icon: Bot },
  { id: "approvals", label: "Approvals", icon: ShieldCheck },
];

interface DashboardLayoutProps {
  activeSection: NavSection;
  onSelectSection: (section: NavSection) => void;
  pendingApprovalsCount?: number;
  children: ReactNode;
}

export function DashboardLayout({
  activeSection,
  onSelectSection,
  pendingApprovalsCount = 0,
  children,
}: DashboardLayoutProps) {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const navigate = useNavigate();
  const { user, businesses, activeBusinessId, logout } = useAuthStore();
  const activeBusiness = businesses.find((b) => b.id === activeBusinessId);

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  const sidebarContent = (
    <div className="flex h-full flex-col bg-white border-r border-slate-200">
      <div className="flex items-center justify-between border-b border-slate-200 px-4 py-4">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand-600 text-sm font-bold text-white">
            EB
          </div>
          <div>
            <h1 className="text-base font-bold leading-tight text-slate-900">
              EasyBiz AI
            </h1>
            <p className="text-[11px] text-slate-500">Business OS · AI Copilot</p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setSidebarOpen(false)}
          className="rounded-md p-1 text-slate-500 hover:bg-slate-100 lg:hidden"
          aria-label="Close navigation"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <div className="p-3">
        <WorkspaceSwitcher />
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-2">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = activeSection === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                onSelectSection(item.id);
                setSidebarOpen(false);
              }}
              className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-sm font-medium transition ${
                isActive
                  ? "bg-brand-50 text-brand-700"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
              }`}
            >
              <span className="flex items-center gap-2.5">
                <Icon className="h-4 w-4 shrink-0" />
                {item.label}
              </span>
              {item.id === "approvals" && pendingApprovalsCount > 0 ? (
                <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold text-amber-800">
                  {pendingApprovalsCount}
                </span>
              ) : item.phaseBadge ? (
                <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-500">
                  {item.phaseBadge}
                </span>
              ) : null}
            </button>
          );
        })}
      </nav>

      <div className="border-t border-slate-200 p-3">
        <div className="mb-2 flex items-center justify-between px-2">
          <div className="min-w-0">
            <p className="truncate text-sm font-medium text-slate-900">
              {user?.name}
            </p>
            <p className="truncate text-xs text-slate-500">{user?.email}</p>
          </div>
        </div>
        <button
          type="button"
          onClick={handleLogout}
          className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium text-red-600 transition hover:bg-red-50"
        >
          <LogOut className="h-4 w-4" />
          Sign out
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50">
      {/* Desktop sidebar */}
      <aside className="hidden w-64 shrink-0 lg:block">{sidebarContent}</aside>

      {/* Mobile drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-900/40"
            onClick={() => setSidebarOpen(false)}
          />
          <aside className="relative z-50 w-72 max-w-full">
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="rounded-md p-1.5 text-slate-600 hover:bg-slate-100 lg:hidden"
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <p className="text-sm font-semibold text-slate-900">
                {activeBusiness?.name ?? "EasyBiz AI"}
              </p>
              <p className="text-xs text-slate-500">
                {activeBusiness
                  ? `Role: ${activeBusiness.role.toUpperCase()} · Timezone: ${activeBusiness.timezone}`
                  : "No active business selected"}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {pendingApprovalsCount > 0 && (
              <button
                type="button"
                onClick={() => onSelectSection("approvals")}
                className="inline-flex items-center gap-1.5 rounded-full bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-800 ring-1 ring-amber-200 hover:bg-amber-100"
              >
                <ShieldCheck className="h-3.5 w-3.5" />
                {pendingApprovalsCount} Pending Approval
                {pendingApprovalsCount > 1 ? "s" : ""}
              </button>
            )}
            <span className="hidden items-center rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-700 sm:inline-flex">
              Deterministic Core Active
            </span>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6">{children}</main>
      </div>
    </div>
  );
}
