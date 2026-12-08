import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";

import { businessApi, extractErrorMessage } from "../../services/apiClient";
import { useAuthStore } from "../../stores/authStore";

const BUSINESS_TYPES = [
  { value: "retail_grocery", label: "Retail & Grocery" },
  { value: "restaurant_cafe", label: "Restaurants & Cafes" },
  { value: "clothing_fashion", label: "Clothing & Fashion" },
  { value: "wholesale_distribution", label: "Wholesale & Distribution" },
  { value: "electronics", label: "Electronics" },
  { value: "small_manufacturing", label: "Small Manufacturing" },
  { value: "services", label: "Service Businesses" },
];

export function OnboardingPage() {
  const navigate = useNavigate();
  const { businesses, setBusinesses, setActiveBusinessId } = useAuthStore();

  const [name, setName] = useState("");
  const [businessType, setBusinessType] = useState("retail_grocery");
  const [gstin, setGstin] = useState("");
  const [address, setAddress] = useState("");
  const [defaultBranchName, setDefaultBranchName] = useState("Main Branch");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const created = await businessApi.create({
        name,
        business_type: businessType,
        gstin: gstin.trim() || undefined,
        address: address.trim() || undefined,
        default_branch_name: defaultBranchName,
      });
      const updatedList = await businessApi.list();
      setBusinesses(updatedList);
      setActiveBusinessId(created.id);
      navigate("/dashboard");
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#FFFDF7] px-4 py-12 font-['Inter',sans-serif] text-[#24123A]">
      <div className="w-full max-w-lg rounded-3xl border border-[#24123A]/10 bg-white p-6 shadow-xl shadow-[#24123A]/10 sm:p-8">
        <div className="mb-6">
          <span className="inline-flex items-center rounded-full bg-[#FFF4E0] px-3 py-1 text-xs font-bold text-[#24123A]">
            Workspace Setup
          </span>
          <h1 className="mt-3 text-2xl font-extrabold text-[#24123A]">
            Set up your business
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Creates your multi-tenant business workspace, default branch, and owner
            membership (INR · Asia/Kolkata).
          </p>
        </div>

        {error && (
          <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="mb-1 block text-sm font-medium text-slate-700">
              Business name
            </label>
            <input
              type="text"
              required
              minLength={2}
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Patel Kirana Store"
              className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-sm font-medium text-slate-700">
                Business type
              </label>
              <select
                value={businessType}
                onChange={(e) => setBusinessType(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
              >
                {BUSINESS_TYPES.map((t) => (
                  <option key={t.value} value={t.value}>
                    {t.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-sm font-medium text-slate-700">
                GSTIN (optional)
              </label>
              <input
                type="text"
                maxLength={15}
                value={gstin}
                onChange={(e) => setGstin(e.target.value.toUpperCase())}
                placeholder="24AAACP1234A1Z5"
                className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm uppercase focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-sm font-medium text-slate-700">
              Default branch name
            </label>
            <input
              type="text"
              required
              minLength={2}
              value={defaultBranchName}
              onChange={(e) => setDefaultBranchName(e.target.value)}
              placeholder="Main Branch"
              className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
            />
          </div>

          <div>
            <label className="mb-1 block text-sm font-medium text-slate-700">
              Business address (optional)
            </label>
            <textarea
              rows={2}
              value={address}
              onChange={(e) => setAddress(e.target.value)}
              placeholder="Shop 12, MG Road, Ahmedabad"
              className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
            />
          </div>

          <div className="flex items-center gap-3 pt-2">
            {businesses.length > 0 && (
              <button
                type="button"
                onClick={() => navigate("/dashboard")}
                className="rounded-lg border border-slate-300 px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
            )}
            <button
              type="submit"
              disabled={loading}
              className="flex-1 rounded-xl bg-[#24123A] px-4 py-3 text-sm font-bold text-white shadow-sm transition hover:bg-[#3A2159] disabled:opacity-60"
            >
              {loading ? "Creating workspace..." : "Create Business Workspace"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
