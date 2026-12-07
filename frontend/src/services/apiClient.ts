import axios, { AxiosError } from "axios";

import { useAuthStore } from "../stores/authStore";
import type {
  AuthResponse,
  BusinessDetail,
  BusinessSummary,
  Category,
  CreateBusinessPayload,
  CreateProductPayload,
  CreateSalePayload,
  Customer,
  CustomerDetail,
  Product,
  Sale,
  StockBalance,
  StockMovement,
  StockMovementCreatePayload,
  Supplier,
  TokenPair,
  Unit,
  Warehouse,
} from "../types/api";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";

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
            { refresh_token: refreshToken }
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
  listProducts: async (params?: {
    search?: string;
    low_stock?: boolean;
  }): Promise<Product[]> => {
    const res = await apiClient.get<Product[]>("/inventory/products", { params });
    return res.data;
  },
  createProduct: async (payload: CreateProductPayload): Promise<Product> => {
    const res = await apiClient.post<Product>("/inventory/products", payload);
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
    return res.data;
  },
  refund: async (saleId: string, reason: string): Promise<Sale> => {
    const res = await apiClient.post<Sale>(`/sales/${saleId}/refund`, {
      reason,
    });
    return res.data;
  },
};
