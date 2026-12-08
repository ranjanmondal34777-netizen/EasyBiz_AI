import { lazy, Suspense, type ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import LandingPage from "./pages/landing/LandingPage";
import { useAuthStore } from "./stores/authStore";

const AuthPage = lazy(() => import("./pages/auth/AuthPage"));
const OnboardingPage = lazy(() =>
  import("./pages/dashboard/OnboardingPage").then((m) => ({
    default: m.OnboardingPage,
  }))
);
const OverviewPage = lazy(() =>
  import("./pages/dashboard/OverviewPage").then((m) => ({
    default: m.OverviewPage,
  }))
);

function RouteSkeleton() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-[#FFFDF7] p-6">
      <div className="w-full max-w-md space-y-4 rounded-3xl border border-[#24123A]/10 bg-white p-8 shadow-sm">
        <div className="h-6 w-36 animate-pulse rounded-lg bg-[#FFF4E0]" />
        <div className="h-4 w-full animate-pulse rounded-lg bg-slate-100" />
        <div className="h-10 w-full animate-pulse rounded-xl bg-slate-100" />
      </div>
    </div>
  );
}

function RequireAuth({ children }: { children: ReactNode }) {
  const accessToken = useAuthStore((s) => s.accessToken);
  if (!accessToken) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

function RequireBusiness({ children }: { children: ReactNode }) {
  const accessToken = useAuthStore((s) => s.accessToken);
  const businesses = useAuthStore((s) => s.businesses);

  if (!accessToken) {
    return <Navigate to="/login" replace />;
  }
  if (businesses.length === 0) {
    return <Navigate to="/onboarding" replace />;
  }
  return <>{children}</>;
}

export function App() {
  return (
    <BrowserRouter>
      <Suspense fallback={<RouteSkeleton />}>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<AuthPage initialMode="login" />} />
          <Route path="/register" element={<AuthPage initialMode="signup" />} />
          <Route
            path="/onboarding"
            element={
              <RequireAuth>
                <OnboardingPage />
              </RequireAuth>
            }
          />
          <Route
            path="/dashboard/*"
            element={
              <RequireBusiness>
                <OverviewPage />
              </RequireBusiness>
            }
          />
          <Route
            path="/approvals"
            element={
              <RequireBusiness>
                <OverviewPage initialSection="approvals" />
              </RequireBusiness>
            }
          />
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </Suspense>
    </BrowserRouter>
  );
}

export default App;
