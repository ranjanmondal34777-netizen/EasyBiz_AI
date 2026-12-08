import axios, { AxiosError } from "axios";

import { useAuthStore } from "../stores/authStore";
import { useDashboardCacheStore } from "../stores/dashboardCacheStore";
import {
  invalidateCatalogCache,
  readCatalogCache,
  writeCatalogCache,
} from "../utils/catalogCache";
import type {
  Account,
  AccountType,
  AgentApproval,
  AgentDefinition,
  AgentRunDetail,
  AIChatResponse,
  AIStatusResponse,
  ApprovalStatus,
  AuthResponse,
  BusinessDetail,
  BusinessSummary,
  Category,
  CreateBusinessPayload,
  CreateInvoicePayload,
  CreateProductPayload,
  CreateSalePayload,
  CreditNote,
  Customer,
  CustomerDetail,
  Expense,
  FinancialReportSummary,
  InviteStaffPayload,
  Invoice,
  InvoicePayment,
  InvoicePaymentMethod,
  InvoiceStatus,
  JournalEntry,
  NotificationEvent,
  Product,
  PurchaseOrder,
  ReturnReasonCategory,
  Sale,
  SaleReturnResponse,
  StaffMember,
  StockBalance,
  StockMovement,
  StockMovementCreatePayload,
  StockWriteOffResponse,
  Supplier,
  SupplierProduct,
  TokenPair,
  Unit,
  UpdateBusinessPayload,
  Warehouse,
  WriteOffReason,
} from "../types/api";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ||
  import.meta.env.VITE_API_URL ||
  "http://localhost:8000/api/v1";

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

apiClient.interceptors.request.use((config) => {
  const { accessToken, activeBusinessId } = useAuthStore.getState();
  if (accessToken) {
    config.headers.Authorization = `Bearer ${accessToken}`;
  }
  if (activeBusinessId) {
    config.headers["X-Business-ID"] = activeBusinessId;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as
      | (typeof error.config & { _retry?: boolean })
      | undefined;

    if (
      error.response?.status === 401 &&
      originalRequest &&
      !originalRequest._retry &&
      !originalRequest.url?.includes("/auth/login") &&
      !originalRequest.url?.includes("/auth/refresh")
    ) {
      const { refreshToken, setTokens, logout } = useAuthStore.getState();
      if (refreshToken) {
        originalRequest._retry = true;
        try {
          const res = await axios.post<TokenPair>(
            `${API_BASE_URL}/auth/refresh`,
            { refresh_token: refreshToken },
            { timeout: 10000 }
          );
          setTokens(res.data);
          originalRequest.headers.Authorization = `Bearer ${res.data.access_token}`;
          return apiClient(originalRequest);
        } catch {
          logout();
        }
      } else {
        logout();
      }
    }
    const readable = extractErrorMessage(error);
    if (readable) {
      error.message = readable;
    }
    return Promise.reject(error);
  }
);

interface ValidationDetailItem {
  loc?: Array<string | number>;
  msg?: string;
}

function formatValidationItems(items: ValidationDetailItem[]): string | null {
  const messages = items
    .map((item) => {
      if (!item?.msg) return null;
      const cleanMsg = item.msg.replace(/^Value error,\s*/i, "");
      const fieldPath = (item.loc ?? [])
        .filter((part) => part !== "body")
        .join(".");
      return fieldPath ? `${fieldPath}: ${cleanMsg}` : cleanMsg;
    })
    .filter((m): m is string => Boolean(m));

  return messages.length > 0 ? messages.join("; ") : null;
}

export function extractErrorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const data = err.response?.data as
      | {
          error?: { message?: string; details?: ValidationDetailItem[] | unknown };
          detail?: string | ValidationDetailItem[];
        }
      | undefined;

    if (Array.isArray(data?.error?.details)) {
      const formatted = formatValidationItems(data.error.details);
      if (formatted) return formatted;
    }
    if (data?.error?.message) return data.error.message;

    if (Array.isArray(data?.detail)) {
      const formatted = formatValidationItems(data.detail);
      if (formatted) return formatted;
    }
    if (data?.detail) return String(data.detail);
    if (err.message) return err.message;
  }
  if (err instanceof Error && err.message) {
    return err.message;
  }
  return "An unexpected error occurred";
}

export { warmupBackendHealth } from "../utils/warmup";

export const authApi = {
  register: async (payload: {
    name: string;
    email: string;
    phone?: string;
    password: string;
  }): Promise<AuthResponse> => {
    const res = await apiClient.post<AuthResponse>("/auth/register", payload);
    return res.data;
  },

  login: async (payload: {
    email: string;
    password: string;
  }): Promise<AuthResponse> => {
    const res = await apiClient.post<AuthResponse>("/auth/login", payload);
    return res.data;
  },

  demoLogin: async (options?: {
    signal?: AbortSignal;
    timeoutMs?: number;
  }): Promise<AuthResponse> => {
    const res = await apiClient.post<AuthResponse>(
      "/auth/demo-login",
      {},
      {
        timeout: options?.timeoutMs ?? 45000,
        signal: options?.signal,
      }
    );
    return res.data;
  },
};

export const businessApi = {
  list: async (): Promise<BusinessSummary[]> => {
    const res = await apiClient.get<BusinessSummary[]>("/businesses");
    return res.data;
  },

  create: async (payload: CreateBusinessPayload): Promise<BusinessDetail> => {
    const res = await apiClient.post<BusinessDetail>("/businesses", payload);
    return res.data;
  },

  getDetail: async (businessId: string): Promise<BusinessDetail> => {
    const res = await apiClient.get<BusinessDetail>(`/businesses/${businessId}`);
    return res.data;
  },

  update: async (
    businessId: string,
    payload: UpdateBusinessPayload
  ): Promise<BusinessDetail> => {
    const res = await apiClient.patch<BusinessDetail>(
      `/businesses/${businessId}`,
      payload
    );
    return res.data;
  },

  listStaff: async (businessId: string): Promise<StaffMember[]> => {
    const res = await apiClient.get<StaffMember[]>(
      `/businesses/${businessId}/staff`
    );
    return res.data;
  },

  inviteStaff: async (
    businessId: string,
    payload: InviteStaffPayload
  ): Promise<StaffMember> => {
    const res = await apiClient.post<StaffMember>(
      `/businesses/${businessId}/staff`,
      payload
    );
    return res.data;
  },

  revokeStaff: async (
    businessId: string,
    membershipId: string
  ): Promise<StaffMember> => {
    const res = await apiClient.delete<StaffMember>(
      `/businesses/${businessId}/staff/${membershipId}`
    );
    return res.data;
  },
};

export const catalogApi = {
  listCategories: async (): Promise<Category[]> => {
    const res = await apiClient.get<Category[]>("/categories");
    return res.data;
  },
  createCategory: async (payload: {
    name: string;
    description?: string;
  }): Promise<Category> => {
    const res = await apiClient.post<Category>("/categories", payload);
    return res.data;
  },
  listUnits: async (): Promise<Unit[]> => {
    const res = await apiClient.get<Unit[]>("/units");
    return res.data;
  },
  createUnit: async (payload: { name: string; symbol: string }): Promise<Unit> => {
    const res = await apiClient.post<Unit>("/units", payload);
    return res.data;
  },
};

export const inventoryApi = {
  getCachedProducts: (): Product[] | null => {
    const businessId = useAuthStore.getState().activeBusinessId;
    return businessId ? readCatalogCache(businessId) : null;
  },
  listProducts: async (params?: {
    search?: string;
    low_stock?: boolean;
    expiring_soon?: boolean;
  }): Promise<Product[]> => {
    const res = await apiClient.get<Product[]>("/inventory/products", { params });
    if (!params?.search && !params?.low_stock && !params?.expiring_soon) {
      const businessId = useAuthStore.getState().activeBusinessId;
      if (businessId) writeCatalogCache(businessId, res.data);
    }
    return res.data;
  },
  createProduct: async (payload: CreateProductPayload): Promise<Product> => {
    const res = await apiClient.post<Product>("/inventory/products", payload);
    const bizId = useAuthStore.getState().activeBusinessId;
    invalidateCatalogCache(bizId);
    useDashboardCacheStore.getState().clearBusinessCache(bizId);
    return res.data;
  },
  updateProduct: async (
    productId: string,
    payload: Partial<CreateProductPayload> & { is_active?: boolean }
  ): Promise<Product> => {
    const res = await apiClient.patch<Product>(
      `/inventory/products/${productId}`,
      payload
    );
    const bizId = useAuthStore.getState().activeBusinessId;
    invalidateCatalogCache(bizId);
    useDashboardCacheStore.getState().clearBusinessCache(bizId);
    return res.data;
  },
  listWarehouses: async (): Promise<Warehouse[]> => {
    const res = await apiClient.get<Warehouse[]>("/inventory/warehouses");
    return res.data;
  },
  listStock: async (params?: {
    warehouse_id?: string;
    low_stock?: boolean;
  }): Promise<StockBalance[]> => {
    const res = await apiClient.get<StockBalance[]>("/inventory/stock", {
      params,
    });
    return res.data;
  },
  recordMovement: async (
    payload: StockMovementCreatePayload
  ): Promise<StockMovement> => {
    const res = await apiClient.post<StockMovement>(
      "/inventory/movements",
      payload
    );
    const bizId = useAuthStore.getState().activeBusinessId;
    invalidateCatalogCache(bizId);
    useDashboardCacheStore.getState().clearBusinessCache(bizId);
    return res.data;
  },
  writeOff: async (payload: {
    product_id: string;
    warehouse_id?: string | null;
    quantity: string;
    reason: WriteOffReason;
    notes?: string;
  }): Promise<StockWriteOffResponse> => {
    const res = await apiClient.post<StockWriteOffResponse>(
      "/inventory/write-off",
      payload
    );
    const bizId = useAuthStore.getState().activeBusinessId;
    invalidateCatalogCache(bizId);
    useDashboardCacheStore.getState().clearBusinessCache(bizId);
    return res.data;
  },
};

export const partiesApi = {
  listCustomers: async (search?: string): Promise<Customer[]> => {
    const res = await apiClient.get<Customer[]>("/customers", {
      params: search ? { search } : undefined,
    });
    return res.data;
  },
  createCustomer: async (payload: {
    name: string;
    phone?: string;
    email?: string;
    gstin?: string;
    notes?: string;
    addresses?: {
      label: string;
      line1: string;
      city?: string;
      state?: string;
      postal_code?: string;
    }[];
  }): Promise<CustomerDetail> => {
    const res = await apiClient.post<CustomerDetail>("/customers", payload);
    return res.data;
  },
  getCustomer: async (customerId: string): Promise<CustomerDetail> => {
    const res = await apiClient.get<CustomerDetail>(`/customers/${customerId}`);
    return res.data;
  },
  recordCustomerPayment: async (
    customerId: string,
    payload: {
      amount: string;
      payment_method: InvoicePaymentMethod;
      payment_date?: string;
      notes?: string;
    }
  ): Promise<CustomerDetail> => {
    const res = await apiClient.post<CustomerDetail>(
      `/customers/${customerId}/payments`,
      payload
    );
    const bizId = useAuthStore.getState().activeBusinessId;
    useDashboardCacheStore.getState().clearBusinessCache(bizId);
    return res.data;
  },
  listSuppliers: async (search?: string): Promise<Supplier[]> => {
    const res = await apiClient.get<Supplier[]>("/suppliers", {
      params: search ? { search } : undefined,
    });
    return res.data;
  },
  createSupplier: async (payload: {
    name: string;
    contact_person?: string;
    phone?: string;
    email?: string;
    gstin?: string;
    address?: string;
  }): Promise<Supplier> => {
    const res = await apiClient.post<Supplier>("/suppliers", payload);
    return res.data;
  },
  updateSupplier: async (
    supplierId: string,
    payload: {
      name?: string;
      contact_person?: string;
      phone?: string;
      email?: string;
      gstin?: string;
      address?: string;
    }
  ): Promise<Supplier> => {
    const res = await apiClient.patch<Supplier>(
      `/suppliers/${supplierId}`,
      payload
    );
    return res.data;
  },
};

export const salesApi = {
  list: async (limit = 50): Promise<Sale[]> => {
    const res = await apiClient.get<Sale[]>("/sales", { params: { limit } });
    return res.data;
  },
  get: async (saleId: string): Promise<Sale> => {
    const res = await apiClient.get<Sale>(`/sales/${saleId}`);
    return res.data;
  },
  create: async (payload: CreateSalePayload): Promise<Sale> => {
    const res = await apiClient.post<Sale>("/sales", payload);
    const bizId = useAuthStore.getState().activeBusinessId;
    invalidateCatalogCache(bizId);
    useDashboardCacheStore.getState().clearBusinessCache(bizId);
    return res.data;
  },
  refund: async (saleId: string, reason: string): Promise<Sale> => {
    const res = await apiClient.post<Sale>(`/sales/${saleId}/refund`, {
      reason,
    });
    const bizId = useAuthStore.getState().activeBusinessId;
    invalidateCatalogCache(bizId);
    useDashboardCacheStore.getState().clearBusinessCache(bizId);
    return res.data;
  },
  processReturn: async (
    saleId: string,
    payload: {
      reason_category: ReturnReasonCategory;
      notes?: string;
      items: {
        sale_item_id?: string;
        product_id?: string;
        quantity: string;
      }[];
    }
  ): Promise<SaleReturnResponse> => {
    const res = await apiClient.post<SaleReturnResponse>(
      `/sales/${saleId}/return`,
      payload
    );
    const bizId = useAuthStore.getState().activeBusinessId;
    invalidateCatalogCache(bizId);
    useDashboardCacheStore.getState().clearBusinessCache(bizId);
    return res.data;
  },
};

export const billingApi = {
  listInvoices: async (status?: InvoiceStatus): Promise<Invoice[]> => {
    const res = await apiClient.get<Invoice[]>("/invoices", {
      params: status ? { status } : undefined,
    });
    return res.data;
  },
  createInvoice: async (payload: CreateInvoicePayload): Promise<Invoice> => {
    const res = await apiClient.post<Invoice>("/invoices", payload);
    return res.data;
  },
  finalizeInvoice: async (invoiceId: string): Promise<Invoice> => {
    const res = await apiClient.post<Invoice>(`/invoices/${invoiceId}/finalize`);
    useDashboardCacheStore
      .getState()
      .clearBusinessCache(useAuthStore.getState().activeBusinessId);
    return res.data;
  },
  downloadInvoicePdf: async (
    invoiceId: string,
    filename: string
  ): Promise<void> => {
    const res = await apiClient.get<Blob>(`/invoices/${invoiceId}/pdf`, {
      responseType: "blob",
    });
    const url = window.URL.createObjectURL(res.data);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },
  recordPayment: async (payload: {
    invoice_id: string;
    amount: string;
    method: InvoicePaymentMethod;
    payment_date?: string;
    reference_number?: string;
    notes?: string;
  }): Promise<InvoicePayment> => {
    const res = await apiClient.post<InvoicePayment>("/payments", payload);
    useDashboardCacheStore
      .getState()
      .clearBusinessCache(useAuthStore.getState().activeBusinessId);
    return res.data;
  },
  issueCreditNote: async (
    invoiceId: string,
    payload: {
      reason?: string;
      return_reason_type?: ReturnReasonCategory;
      amount?: string;
      items?: {
        invoice_item_id?: string;
        product_id?: string;
        quantity: string;
      }[];
    }
  ): Promise<CreditNote> => {
    const res = await apiClient.post<CreditNote>(
      `/invoices/${invoiceId}/credit-notes`,
      payload
    );
    const bizId = useAuthStore.getState().activeBusinessId;
    invalidateCatalogCache(bizId);
    useDashboardCacheStore.getState().clearBusinessCache(bizId);
    return res.data;
  },
};

export const financeApi = {
  listAccounts: async (): Promise<Account[]> => {
    const res = await apiClient.get<Account[]>("/finance/accounts");
    return res.data;
  },
  createAccount: async (payload: {
    code: string;
    name: string;
    account_type: AccountType;
  }): Promise<Account> => {
    const res = await apiClient.post<Account>("/finance/accounts", payload);
    return res.data;
  },
  listJournalEntries: async (): Promise<JournalEntry[]> => {
    const res = await apiClient.get<JournalEntry[]>("/finance/journal-entries");
    return res.data;
  },
  listExpenses: async (): Promise<Expense[]> => {
    const res = await apiClient.get<Expense[]>("/expenses");
    return res.data;
  },
  createExpense: async (payload: {
    vendor_name: string;
    amount: string;
    tax_amount?: string;
    expense_date?: string;
    payment_method: InvoicePaymentMethod;
    expense_account_id?: string | null;
    paid_from_account_id?: string | null;
    reference_number?: string;
    notes?: string;
  }): Promise<Expense> => {
    const res = await apiClient.post<Expense>("/expenses", payload);
    return res.data;
  },
  getReportSummary: async (): Promise<FinancialReportSummary> => {
    const res = await apiClient.get<FinancialReportSummary>(
      "/finance/reports/summary"
    );
    return res.data;
  },
};

export function extractAssistantReplyText(payload: unknown): string {
  if (typeof payload === "string") {
    const trimmed = payload.trim();
    if (trimmed.startsWith("data:")) {
      const chunks = trimmed
        .split(/\r?\n/)
        .filter((line) => line.startsWith("data:"))
        .map((line) => line.slice(5).trim())
        .filter((chunk) => chunk && chunk !== "[DONE]");
      const parsedTexts: string[] = [];
      for (const chunk of chunks) {
        try {
          const inner = extractAssistantReplyText(JSON.parse(chunk));
          if (inner) parsedTexts.push(inner);
        } catch {
          parsedTexts.push(chunk);
        }
      }
      if (parsedTexts.length > 0) return parsedTexts.join("\n").trim();
    }
    return trimmed;
  }
  if (!payload || typeof payload !== "object") {
    return "";
  }
  const rec = payload as Record<string, unknown>;
  const keys = [
    "reply",
    "message",
    "answer",
    "summary",
    "text",
    "final_response",
    "content",
  ];
  for (const key of keys) {
    const val = rec[key];
    if (typeof val === "string" && val.trim()) {
      return val.trim();
    }
  }
  if (rec.data && typeof rec.data === "object") {
    const nested = extractAssistantReplyText(rec.data);
    if (nested) return nested;
  }
  return "";
}

function normalizeAIChatResponse(raw: unknown): AIChatResponse {
  if (typeof raw === "string") {
    const parsedReply = extractAssistantReplyText(raw);
    return {
      run_id: `run-${Date.now()}`,
      conversation_id: "",
      reply: parsedReply,
      agents_used: [],
      cards: [],
      approvals_created: [],
      used_fallback: false,
      provider: "assistant",
      total_tokens: 0,
      created_at: new Date().toISOString(),
    };
  }
  const obj = (raw ?? {}) as Partial<AIChatResponse> & Record<string, unknown>;
  const extracted = extractAssistantReplyText(obj);
  return {
    run_id: String(obj.run_id ?? `run-${Date.now()}`),
    conversation_id: String(obj.conversation_id ?? ""),
    reply: extracted,
    message: typeof obj.message === "string" ? obj.message : extracted,
    summary: typeof obj.summary === "string" ? obj.summary : extracted,
    agents_used: Array.isArray(obj.agents_used) ? obj.agents_used : [],
    cards: Array.isArray(obj.cards) ? obj.cards : [],
    approvals_created: Array.isArray(obj.approvals_created)
      ? obj.approvals_created
      : [],
    used_fallback: Boolean(obj.used_fallback),
    provider: String(obj.provider ?? "assistant"),
    total_tokens: Number(obj.total_tokens ?? 0),
    created_at: String(obj.created_at ?? new Date().toISOString()),
  };
}

export const aiApi = {
  getStatus: async (): Promise<AIStatusResponse> => {
    const res = await apiClient.get<AIStatusResponse>("/ai/status", {
      timeout: 15000,
    });
    return res.data;
  },
  chat: async (
    payload: {
      message: string;
      conversation_id?: string;
    },
    options?: { signal?: AbortSignal; timeoutMs?: number }
  ): Promise<AIChatResponse> => {
    const res = await apiClient.post<AIChatResponse>("/ai/chat", payload, {
      timeout: options?.timeoutMs ?? 30000,
      signal: options?.signal,
    });
    return normalizeAIChatResponse(res.data);
  },
  listAgents: async (): Promise<AgentDefinition[]> => {
    const res = await apiClient.get<AgentDefinition[]>("/agents");
    return res.data;
  },
  getRunDetail: async (runId: string): Promise<AgentRunDetail> => {
    const res = await apiClient.get<AgentRunDetail>(`/agents/runs/${runId}`);
    return res.data;
  },
  runWorkflow: async (
    workflow:
      | "low-stock-purchasing"
      | "daily-report"
      | "customer-retention"
      | "profit-decline",
    params?: Record<string, unknown>,
    options?: { signal?: AbortSignal; timeoutMs?: number }
  ): Promise<AIChatResponse> => {
    const res = await apiClient.post<AIChatResponse>(
      `/ai/workflows/${workflow}`,
      params ?? {},
      {
        timeout: options?.timeoutMs ?? 30000,
        signal: options?.signal,
      }
    );
    return normalizeAIChatResponse(res.data);
  },
};

export const approvalsApi = {
  list: async (status?: ApprovalStatus): Promise<AgentApproval[]> => {
    const res = await apiClient.get<AgentApproval[]>("/approvals", {
      params: status ? { status } : undefined,
    });
    return res.data;
  },
  approve: async (
    approvalId: string,
    reviewNotes?: string
  ): Promise<AgentApproval> => {
    const res = await apiClient.post<AgentApproval>(
      `/approvals/${approvalId}/approve`,
      reviewNotes ? { review_notes: reviewNotes } : {}
    );
    return res.data;
  },
  reject: async (
    approvalId: string,
    reviewNotes?: string
  ): Promise<AgentApproval> => {
    const res = await apiClient.post<AgentApproval>(
      `/approvals/${approvalId}/reject`,
      reviewNotes ? { review_notes: reviewNotes } : {}
    );
    return res.data;
  },
  listNotifications: async (): Promise<NotificationEvent[]> => {
    const res = await apiClient.get<NotificationEvent[]>(
      "/approvals/notifications"
    );
    return res.data;
  },
};

export const procurementApi = {
  listPurchaseOrders: async (): Promise<PurchaseOrder[]> => {
    const res = await apiClient.get<PurchaseOrder[]>("/purchase-orders");
    return res.data;
  },
  createPurchaseOrder: async (payload: {
    supplier_id: string;
    notes?: string;
    items: { product_id: string; quantity: string; unit_cost?: string }[];
  }): Promise<PurchaseOrder> => {
    const res = await apiClient.post<PurchaseOrder>("/purchase-orders", payload);
    return res.data;
  },
  receivePurchaseOrder: async (poId: string): Promise<PurchaseOrder> => {
    const res = await apiClient.post<PurchaseOrder>(
      `/purchase-orders/${poId}/receive`
    );
    invalidateCatalogCache(useAuthStore.getState().activeBusinessId);
    return res.data;
  },
  listSupplierProducts: async (
    supplierId: string
  ): Promise<SupplierProduct[]> => {
    const res = await apiClient.get<SupplierProduct[]>(
      `/suppliers/${supplierId}/products`
    );
    return res.data;
  },
  linkSupplierProduct: async (
    supplierId: string,
    payload: {
      product_id: string;
      supplier_sku?: string;
      unit_cost: string;
      lead_time_days: number;
      is_preferred: boolean;
    }
  ): Promise<SupplierProduct> => {
    const res = await apiClient.post<SupplierProduct>(
      `/suppliers/${supplierId}/products`,
      payload
    );
    return res.data;
  },
};
