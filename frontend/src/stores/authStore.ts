import { create } from "zustand";
import { persist } from "zustand/middleware";

import type { BusinessSummary, TokenPair, User } from "../types/api";
import { useDashboardCacheStore } from "./dashboardCacheStore";

interface AuthState {
  user: User | null;
  accessToken: string | null;
  refreshToken: string | null;
  businesses: BusinessSummary[];
  activeBusinessId: string | null;
  isDemo: boolean;
  setSession: (user: User, tokens: TokenPair, isDemo?: boolean) => void;
  setTokens: (tokens: TokenPair) => void;
  setBusinesses: (businesses: BusinessSummary[]) => void;
  setActiveBusinessId: (businessId: string | null) => void;
  logout: () => void;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      user: null,
      accessToken: null,
      refreshToken: null,
      businesses: [],
      activeBusinessId: null,
      isDemo: false,

      setSession: (user, tokens, isDemo = false) =>
        set({
          user,
          accessToken: tokens.access_token,
          refreshToken: tokens.refresh_token,
          isDemo: Boolean(isDemo || user.email.toLowerCase() === "demo@easybiz.in"),
        }),

      setTokens: (tokens) =>
        set({
          accessToken: tokens.access_token,
          refreshToken: tokens.refresh_token,
        }),

      setBusinesses: (businesses) => {
        const currentActive = get().activeBusinessId;
        const stillValid = businesses.some((b) => b.id === currentActive);
        set({
          businesses,
          activeBusinessId: stillValid
            ? currentActive
            : (businesses[0]?.id ?? null),
        });
      },

      setActiveBusinessId: (businessId) => set({ activeBusinessId: businessId }),

      logout: () => {
        useDashboardCacheStore.getState().clearBusinessCache();
        set({
          user: null,
          accessToken: null,
          refreshToken: null,
          businesses: [],
          activeBusinessId: null,
          isDemo: false,
        });
      },
    }),
    {
      name: "easybiz-auth-storage",
    }
  )
);
