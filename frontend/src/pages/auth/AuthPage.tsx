import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Eye,
  EyeOff,
  Lock,
  Mail,
  MapPin,
  ShieldCheck,
  Sparkles,
  Store,
  User,
} from "lucide-react";

import {
  authApi,
  businessApi,
  extractErrorMessage,
  warmupBackendHealth,
} from "../../services/apiClient";
import { useAuthStore } from "../../stores/authStore";

const INDIAN_STATES = [
  "West Bengal (19)",
  "Maharashtra (27)",
  "Karnataka (29)",
  "Delhi (07)",
  "Tamil Nadu (33)",
  "Gujarat (24)",
  "Uttar Pradesh (09)",
  "Rajasthan (08)",
  "Telangana (36)",
];

const GSTIN_REGEX = /^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$/;

interface AuthPageProps {
  initialMode?: "login" | "signup";
}

export default function AuthPage({ initialMode = "login" }: AuthPageProps) {
  const navigate = useNavigate();
  const { setSession, setBusinesses } = useAuthStore();

  const [mode, setMode] = useState<"login" | "signup">(initialMode);
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [demoLoading, setDemoLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Login fields
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [rememberMe, setRememberMe] = useState(false);

  // Signup-only fields
  const [fullName, setFullName] = useState("");
  const [storeName, setStoreName] = useState("");
  const [stateCode, setStateCode] = useState("West Bengal (19)");
  const [gstin, setGstin] = useState("");

  useEffect(() => {
    warmupBackendHealth();
  }, []);

  useEffect(() => {
    setMode(initialMode);
    setError(null);
  }, [initialMode]);

  const handleDemoLogin = async () => {
    setError(null);
    setDemoLoading(true);
    const controller = new AbortController();
    const timeoutId = window.setTimeout(() => controller.abort(), 45000);
    try {
      const auth = await authApi.demoLogin({
        signal: controller.signal,
        timeoutMs: 45000,
      });
      setSession(auth.user, auth.tokens, auth.is_demo ?? true);
      const businesses = await businessApi.list();
      setBusinesses(businesses);
      navigate("/dashboard");
    } catch (err: unknown) {
      const isTimeout =
        controller.signal.aborted ||
        (err instanceof Error &&
          (err.name === "CanceledError" ||
            err.name === "AbortError" ||
            err.message.toLowerCase().includes("timeout")));
      setError(
        isTimeout
          ? "Live Demo server is still waking up from cold start (45s timeout). Please wait a few seconds and click Try Live Demo Store again."
          : extractErrorMessage(err)
      );
    } finally {
      window.clearTimeout(timeoutId);
      setDemoLoading(false);
    }
  };

  const switchMode = (nextMode: "login" | "signup") => {
    setMode(nextMode);
    setError(null);
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!email.trim() || !password.trim()) {
      setError("Please enter your email address and password.");
      return;
    }

    const cleanGstin = gstin.trim().toUpperCase();
    if (mode === "signup") {
      if (!fullName.trim() || !storeName.trim()) {
        setError("Please enter your name and your shop's name.");
        return;
      }
      if (password.length < 8) {
        setError("Password must be at least 8 characters long.");
        return;
      }
      if (cleanGstin && !GSTIN_REGEX.test(cleanGstin)) {
        setError("GSTIN must be a valid 15-character Indian GSTIN.");
        return;
      }
    }

    setLoading(true);
    try {
      if (mode === "login") {
        const auth = await authApi.login({
          email: email.trim(),
          password,
        });
        setSession(auth.user, auth.tokens);
        const businesses = await businessApi.list();
        setBusinesses(businesses);
        const targetRoute =
          businesses.length === 0
            ? "/onboarding"
            : businesses[0].role === "cashier"
              ? "/dashboard/sales"
              : "/dashboard";
        navigate(targetRoute);
      } else {
        const auth = await authApi.register({
          name: fullName.trim(),
          email: email.trim(),
          password,
        });
        setSession(auth.user, auth.tokens);

        const createdBiz = await businessApi.create({
          name: storeName.trim(),
          business_type: "retail_grocery",
          gstin: cleanGstin || undefined,
          address: stateCode,
          default_branch_name: "Main Branch",
        });
        const businesses = await businessApi.list();
        setBusinesses(
          businesses.length > 0
            ? businesses
            : [
                {
                  id: createdBiz.id,
                  name: createdBiz.name,
                  business_type: createdBiz.business_type,
                  gstin: createdBiz.gstin,
                  upi_id: createdBiz.upi_id ?? null,
                  address: createdBiz.address,
                  currency: createdBiz.currency,
                  timezone: createdBiz.timezone,
                  role: createdBiz.role,
                  is_active: createdBiz.is_active,
                  created_at: createdBiz.created_at,
                },
              ]
        );
        navigate("/dashboard");
      }
    } catch (err: unknown) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#FFFDF7] font-['Inter',sans-serif] text-[#24123A] antialiased selection:bg-[#FFD76A] selection:text-[#24123A]">
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
      `}</style>

      <div className="mx-auto grid min-h-screen max-w-7xl lg:grid-cols-12">
        {/* LEFT PANEL: Warm Daylight Store Story & Trust */}
        <aside className="relative hidden flex-col justify-between overflow-hidden bg-gradient-to-br from-[#FFF4E0] via-[#FFE6B8] to-[#FFD9A8] p-10 lg:col-span-5 lg:flex xl:p-12">
          <div>
            <Link to="/" className="inline-flex items-center gap-2.5">
              <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#24123A] text-base font-extrabold text-[#FFD76A] shadow-sm">
                EB
              </span>
              <span className="text-xl font-extrabold tracking-tight text-[#24123A]">
                EasyBiz <span className="text-[#2EC4A6]">AI</span>
              </span>
            </Link>

            <div className="mt-12">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-white/80 px-3.5 py-1 text-xs font-semibold text-[#24123A] shadow-sm backdrop-blur">
                <Sparkles className="h-3.5 w-3.5 text-[#2EC4A6]" />
                Built for Indian Retail &amp; Grocery Shops
              </span>

              <h2 className="mt-5 text-3xl font-extrabold leading-tight tracking-tight text-[#24123A] xl:text-4xl">
                {mode === "login"
                  ? "Welcome back to your digital counter."
                  : "Open your digital khata in 60 seconds."}
              </h2>

              <p className="mt-4 text-base leading-relaxed text-[#24123A]/80">
                Bill customers with automatic CGST &amp; SGST splits, catch low-stock items before
                they run out, and approve supplier orders with one tap.
              </p>
            </div>

            {/* Live Store Snapshot Preview Card */}
            <div className="mt-10 rounded-3xl border border-[#24123A]/10 bg-white/95 p-6 shadow-xl shadow-[#24123A]/10">
              <div className="flex items-center justify-between border-b border-slate-100 pb-4">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Today’s Store Pulse
                  </p>
                  <p className="mt-0.5 text-2xl font-extrabold tabular-nums text-[#24123A]">
                    ₹25,480.00
                  </p>
                </div>
                <span className="rounded-full bg-[#2EC4A6]/15 px-3 py-1 text-xs font-bold text-[#147A65]">
                  +18% vs yesterday
                </span>
              </div>

              <div className="mt-4 space-y-3 text-sm">
                <div className="flex items-center justify-between">
                  <span className="text-slate-600">GST Invoices Finalized</span>
                  <span className="font-bold tabular-nums text-[#24123A]">34 bills</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-slate-600">Low-Stock Reorder Draft</span>
                  <span className="rounded-md bg-[#FFD76A]/40 px-2 py-0.5 text-xs font-bold text-[#24123A]">
                    Ready for OK
                  </span>
                </div>
              </div>
            </div>
          </div>

          <div className="mt-10 space-y-2.5 text-sm font-medium text-[#24123A]/85">
            <div className="flex items-center gap-2.5">
              <CheckCircle2 className="h-4 w-4 shrink-0 text-[#1F7A5A]" />
              <span>AI never places orders or sends messages without your approval</span>
            </div>
            <div className="flex items-center gap-2.5">
              <CheckCircle2 className="h-4 w-4 shrink-0 text-[#1F7A5A]" />
              <span>Separate workspace isolation &amp; role access for your cashiers</span>
            </div>
          </div>
        </aside>

        {/* RIGHT PANEL: Crisp Interactive Login / Signup Form */}
        <main className="flex flex-col justify-center px-5 py-10 sm:px-10 lg:col-span-7 lg:px-16 xl:px-24">
          {/* Mobile Brand Bar */}
          <div className="mb-8 flex items-center justify-between lg:hidden">
            <Link to="/" className="inline-flex items-center gap-2">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#24123A] text-sm font-extrabold text-[#FFD76A]">
                EB
              </span>
              <span className="text-lg font-extrabold text-[#24123A]">EasyBiz AI</span>
            </Link>
            <Link
              to="/"
              className="text-sm font-semibold text-slate-600 hover:text-[#24123A]"
            >
              ← Back to home
            </Link>
          </div>

          <div className="mx-auto w-full max-w-md">
            {/* Mode Switcher Tabs */}
            <div
              className="grid grid-cols-2 rounded-2xl bg-[#FFF4E0] p-1.5"
              role="tablist"
              aria-label="Authentication mode"
            >
              <button
                type="button"
                role="tab"
                aria-selected={mode === "login"}
                onClick={() => switchMode("login")}
                className={`rounded-xl py-2.5 text-sm font-bold transition ${
                  mode === "login"
                    ? "bg-[#24123A] text-white shadow-sm"
                    : "text-[#24123A]/75 hover:text-[#24123A]"
                }`}
              >
                Log in
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={mode === "signup"}
                onClick={() => switchMode("signup")}
                className={`rounded-xl py-2.5 text-sm font-bold transition ${
                  mode === "signup"
                    ? "bg-[#24123A] text-white shadow-sm"
                    : "text-[#24123A]/75 hover:text-[#24123A]"
                }`}
              >
                Create account
              </button>
            </div>

            <div className="mt-7">
              <h1 className="text-2xl font-extrabold tracking-tight text-[#24123A] sm:text-3xl">
                {mode === "login" ? "Sign in to EasyBiz AI" : "Create your shop account"}
              </h1>
              <p className="mt-1.5 text-sm text-slate-600">
                {mode === "login"
                  ? "Enter your credentials to open your store workspace."
                  : "Set up your store profile to start billing and tracking inventory."}
              </p>
            </div>

            {error && (
              <div
                role="alert"
                className="mt-5 flex items-start gap-2.5 rounded-2xl border border-[#FF5C8A]/40 bg-[#FF5C8A]/10 p-3.5 text-sm font-medium text-[#9F1239]"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="mt-6 space-y-4" noValidate>
              {mode === "signup" && (
                <>
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div>
                      <label
                        htmlFor="fullName"
                        className="block text-xs font-bold uppercase tracking-wide text-slate-600"
                      >
                        Your Name *
                      </label>
                      <div className="relative mt-1.5">
                        <User className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                        <input
                          id="fullName"
                          type="text"
                          required
                          value={fullName}
                          onChange={(e) => setFullName(e.target.value)}
                          placeholder="Ranjan Mondal"
                          className="w-full rounded-xl border border-slate-300 bg-white py-2.5 pl-10 pr-3.5 text-sm font-medium text-[#24123A] placeholder:text-slate-400 focus:border-[#24123A] focus:outline-none focus:ring-2 focus:ring-[#FFD76A]"
                        />
                      </div>
                    </div>

                    <div>
                      <label
                        htmlFor="storeName"
                        className="block text-xs font-bold uppercase tracking-wide text-slate-600"
                      >
                        Shop / Business Name *
                      </label>
                      <div className="relative mt-1.5">
                        <Store className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                        <input
                          id="storeName"
                          type="text"
                          required
                          value={storeName}
                          onChange={(e) => setStoreName(e.target.value)}
                          placeholder="Mondal General Store"
                          className="w-full rounded-xl border border-slate-300 bg-white py-2.5 pl-10 pr-3.5 text-sm font-medium text-[#24123A] placeholder:text-slate-400 focus:border-[#24123A] focus:outline-none focus:ring-2 focus:ring-[#FFD76A]"
                        />
                      </div>
                    </div>
                  </div>

                  <div className="grid gap-4 sm:grid-cols-2">
                    <div>
                      <label
                        htmlFor="stateCode"
                        className="block text-xs font-bold uppercase tracking-wide text-slate-600"
                      >
                        Store State (For GST)
                      </label>
                      <div className="relative mt-1.5">
                        <MapPin className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                        <select
                          id="stateCode"
                          value={stateCode}
                          onChange={(e) => setStateCode(e.target.value)}
                          className="w-full appearance-none rounded-xl border border-slate-300 bg-white py-2.5 pl-10 pr-3.5 text-sm font-medium text-[#24123A] focus:border-[#24123A] focus:outline-none focus:ring-2 focus:ring-[#FFD76A]"
                        >
                          {INDIAN_STATES.map((st) => (
                            <option key={st} value={st}>
                              {st}
                            </option>
                          ))}
                        </select>
                      </div>
                    </div>

                    <div>
                      <label
                        htmlFor="gstin"
                        className="block text-xs font-bold uppercase tracking-wide text-slate-600"
                      >
                        GSTIN <span className="font-normal text-slate-400">(Optional)</span>
                      </label>
                      <input
                        id="gstin"
                        type="text"
                        maxLength={15}
                        value={gstin}
                        onChange={(e) => setGstin(e.target.value.toUpperCase())}
                        placeholder="19AABCU9603R1ZM"
                        className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm font-medium uppercase tabular-nums text-[#24123A] placeholder:text-slate-400 focus:border-[#24123A] focus:outline-none focus:ring-2 focus:ring-[#FFD76A]"
                      />
                    </div>
                  </div>
                </>
              )}

              <div>
                <label
                  htmlFor="email"
                  className="block text-xs font-bold uppercase tracking-wide text-slate-600"
                >
                  Email Address *
                </label>
                <div className="relative mt-1.5">
                  <Mail className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <input
                    id="email"
                    type="email"
                    autoComplete="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="owner@yourshop.in"
                    className="w-full rounded-xl border border-slate-300 bg-white py-2.5 pl-10 pr-3.5 text-sm font-medium text-[#24123A] placeholder:text-slate-400 focus:border-[#24123A] focus:outline-none focus:ring-2 focus:ring-[#FFD76A]"
                  />
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between">
                  <label
                    htmlFor="password"
                    className="block text-xs font-bold uppercase tracking-wide text-slate-600"
                  >
                    Password *
                  </label>
                  {mode === "login" && (
                    <button
                      type="button"
                      onClick={() =>
                        setError("Contact your workspace administrator or use your recovery email.")
                      }
                      className="text-xs font-semibold text-[#24123A]/75 hover:text-[#24123A] hover:underline"
                    >
                      Forgot password?
                    </button>
                  )}
                </div>

                <div className="relative mt-1.5">
                  <Lock className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <input
                    id="password"
                    type={showPassword ? "text" : "password"}
                    autoComplete={mode === "login" ? "current-password" : "new-password"}
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder={mode === "login" ? "Enter your password" : "Minimum 8 characters"}
                    className="w-full rounded-xl border border-slate-300 bg-white py-2.5 pl-10 pr-11 text-sm font-medium text-[#24123A] placeholder:text-slate-400 focus:border-[#24123A] focus:outline-none focus:ring-2 focus:ring-[#FFD76A]"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    className="absolute right-3 top-1/2 -translate-y-1/2 rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-[#24123A]"
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </div>

              {mode === "login" && (
                <label className="flex cursor-pointer items-center gap-2.5 pt-1 text-sm text-slate-600">
                  <input
                    type="checkbox"
                    checked={rememberMe}
                    onChange={(e) => setRememberMe(e.target.checked)}
                    className="h-4 w-4 rounded border-slate-300 accent-[#24123A]"
                  />
                  <span>Keep me signed in on this counter</span>
                </label>
              )}

              <button
                type="submit"
                disabled={loading || demoLoading}
                className="mt-2 flex w-full items-center justify-center gap-2 rounded-xl bg-[#24123A] px-5 py-3.5 text-sm font-bold text-white shadow-lg shadow-[#24123A]/15 transition hover:bg-[#3A2159] disabled:cursor-not-allowed disabled:opacity-60"
              >
                <span>
                  {loading
                    ? mode === "login"
                      ? "Signing in..."
                      : "Creating your shop..."
                    : mode === "login"
                    ? "Open My Store"
                    : "Create Store Account"}
                </span>
                {!loading && <ArrowRight className="h-4 w-4" />}
              </button>
            </form>

            {mode === "login" && (
              <div className="mt-6 rounded-2xl border border-[#24123A]/15 bg-[#FFF4E0]/80 p-4 shadow-sm">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="inline-flex items-center gap-1.5 text-xs font-extrabold uppercase tracking-wide text-[#1F7A5A]">
                      <Sparkles className="h-3.5 w-3.5" />
                      Isolated Sandbox Store
                    </p>
                    <p className="mt-1 text-sm font-bold text-[#24123A]">
                      Sharma Kirana &amp; General Store (WB · 19)
                    </p>
                    <p className="mt-0.5 text-xs text-slate-600">
                      Demo credentials:{" "}
                      <code className="rounded bg-white px-1.5 py-0.5 font-mono text-[11px] font-semibold text-[#24123A]">
                        demo@easybiz.in
                      </code>{" "}
                      /{" "}
                      <code className="rounded bg-white px-1.5 py-0.5 font-mono text-[11px] font-semibold text-[#24123A]">
                        EasyBizDemo123!
                      </code>
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={handleDemoLogin}
                  disabled={loading || demoLoading}
                  className="mt-3 flex w-full items-center justify-center gap-2 rounded-xl bg-[#FFD76A] px-4 py-2.5 text-sm font-extrabold text-[#24123A] shadow-sm transition hover:bg-[#FFC93C] disabled:cursor-not-allowed disabled:opacity-60"
                >
                  <Store className="h-4 w-4" />
                  <span>
                    {demoLoading
                      ? "Waking Demo Store (up to 45s)..."
                      : "Try Live Demo Store (1-Click)"}
                  </span>
                </button>
              </div>
            )}

            {/* Bottom Mode Toggle & Security Note */}
            <p className="mt-6 text-center text-sm text-slate-600">
              {mode === "login" ? (
                <>
                  New to EasyBiz AI?{" "}
                  <button
                    type="button"
                    onClick={() => switchMode("signup")}
                    className="font-bold text-[#24123A] underline decoration-[#FFD76A] decoration-2 underline-offset-4 hover:text-[#3A2159]"
                  >
                    Create a free shop account
                  </button>
                </>
              ) : (
                <>
                  Already have a shop account?{" "}
                  <button
                    type="button"
                    onClick={() => switchMode("login")}
                    className="font-bold text-[#24123A] underline decoration-[#FFD76A] decoration-2 underline-offset-4 hover:text-[#3A2159]"
                  >
                    Sign in here
                  </button>
                </>
              )}
            </p>

            <div className="mt-8 flex items-center justify-center gap-2 border-t border-slate-200/80 pt-5 text-xs text-slate-500">
              <ShieldCheck className="h-4 w-4 text-[#2EC4A6]" />
              <span>Multi-tenant isolated workspace • Encrypted JWT session</span>
            </div>
          </div>
        </main>
      </div>
    </div>
  );
}
