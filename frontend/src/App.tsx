import { ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { LoginPage } from "./pages/auth/LoginPage";
import { RegisterPage } from "./pages/auth/RegisterPage";
import { OnboardingPage } from "./pages/dashboard/OnboardingPage";
import { OverviewPage } from "./pages/dashboard/OverviewPage";
import LandingPage from "./pages/landing/LandingPage";
import { useAuthStore } from "./stores/authStore";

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
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route
          path="/onboarding"
          element={
            <RequireAuth>
              <OnboardingPage />
            </RequireAuth>
          }
        />
        <Route
          path="/dashboard"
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
    </BrowserRouter>
  );
}

export default App;
