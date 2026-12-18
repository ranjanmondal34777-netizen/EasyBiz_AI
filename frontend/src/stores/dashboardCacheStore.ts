import { create } from "zustand";

import type {
  Account,
  AgentApproval,
  BusinessDetail,
  Category,
  Customer,
  Expense,
  FinancialReportSummary,
  Invoice,
  JournalEntry,
  NotificationEvent,
  Product,
  PurchaseOrder,
  Sale,
  Supplier,
  Unit,
  Warehouse,
} from "../types/api";

export interface OverviewCache {
  business: BusinessDetail | null;
  products: Product[];
  recentSales: Sale[];
  report: FinancialReportSummary | null;
  pendingApprovalsCount?: number;
}

export interface InventoryCache {
  products: Product[];
  categories: Category[];
  units: Unit[];
  warehouses: Warehouse[];
}

export interface SalesCache {
  products: Product[];
  customers: Customer[];
  sales: Sale[];
}

export interface CustomersCache {
  customers: Customer[];
}

export interface SuppliersCache {
  suppliers: Supplier[];
  products: Product[];
  purchaseOrders: PurchaseOrder[];
}

export interface BillingCache {
  invoices: Invoice[];
  customers: Customer[];
  products: Product[];
}

export interface FinanceCache {
  accounts: Account[];
  expenses: Expense[];
  journalEntries: JournalEntry[];
  report: FinancialReportSummary | null;
}

export interface ApprovalsCache {
  approvals: AgentApproval[];
  notifications: NotificationEvent[];
}

export interface BusinessTabCache {
  overview?: OverviewCache;
  inventory?: InventoryCache;
  sales?: SalesCache;
  customers?: CustomersCache;
  suppliers?: SuppliersCache;
  billing?: BillingCache;
  finance?: FinanceCache;
  approvals?: ApprovalsCache;
}

interface DashboardCacheState {
  byBusiness: Record<string, BusinessTabCache>;
  timestamps: Record<string, Partial<Record<keyof BusinessTabCache, number>>>;
  setTabCache: <K extends keyof BusinessTabCache>(
    businessId: string,
    tab: K,
    data: BusinessTabCache[K]
  ) => void;
  clearBusinessCache: (businessId?: string | null) => void;
}

export const useDashboardCacheStore = create<DashboardCacheState>((set) => ({
  byBusiness: {},
  timestamps: {},

  setTabCache: (businessId, tab, data) =>
    set((state) => ({
      byBusiness: {
        ...state.byBusiness,
        [businessId]: {
          ...(state.byBusiness[businessId] ?? {}),
          [tab]: data,
        },
      },
      timestamps: {
        ...state.timestamps,
        [businessId]: {
          ...(state.timestamps[businessId] ?? {}),
          [tab]: Date.now(),
        },
      },
    })),

  clearBusinessCache: (businessId) =>
    set((state) => {
      if (!businessId) {
        return { byBusiness: {}, timestamps: {} };
      }
      const next = { ...state.byBusiness };
      const nextTs = { ...state.timestamps };
      delete next[businessId];
      delete nextTs[businessId];
      return { byBusiness: next, timestamps: nextTs };
    }),
}));

export function getTabCache<K extends keyof BusinessTabCache>(
  businessId: string | null | undefined,
  tab: K
): BusinessTabCache[K] | undefined {
  if (!businessId) return undefined;
  return useDashboardCacheStore.getState().byBusiness[businessId]?.[tab];
}

export function isTabCacheFresh<K extends keyof BusinessTabCache>(
  businessId: string | null | undefined,
  tab: K,
  maxAgeMs = 15000
): boolean {
  if (!businessId) return false;
  const ts = useDashboardCacheStore.getState().timestamps[businessId]?.[tab];
  if (!ts) return false;
  return Date.now() - ts < maxAgeMs;
}
