import axios, { AxiosError } from "axios";

import { useAuthStore } from "../stores/authStore";
import type {
  AuthResponse,
  BusinessDetail,
  BusinessSummary,
  CreateBusinessPayload,
  TokenPair,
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
    return Promise.reject(error);
  }
);

export function extractErrorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const data = err.response?.data as
      | { error?: { message?: string }; detail?: string }
      | undefined;
    if (data?.error?.message) return data.error.message;
    if (data?.detail) return String(data.detail);
    if (err.message) return err.message;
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
