import {
  Building2,
  CheckCircle2,
  Lock,
  MapPin,
  QrCode,
  Save,
  ShieldCheck,
  Store,
  User,
  UserPlus,
  Users,
  UserX,
} from "lucide-react";
import { FormEvent, useCallback, useEffect, useState } from "react";

import { businessApi, extractErrorMessage } from "../../services/apiClient";
import { useAuthStore } from "../../stores/authStore";
import type { BusinessDetail, StaffMember } from "../../types/api";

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

const BUSINESS_TYPES = [
  { value: "retail_grocery", label: "Retail & Kirana Grocery" },
  { value: "pharmacy", label: "Pharmacy & Medical Store" },
  { value: "electronics", label: "Electronics & Appliances" },
  { value: "apparel", label: "Apparel & Footwear" },
  { value: "restaurant", label: "Cafe & Food Service" },
  { value: "wholesale", label: "Wholesale Distribution" },
];

const GSTIN_REGEX = /^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$/;
const UPI_ID_REGEX = /^[a-zA-Z0-9._-]{2,64}@[a-zA-Z0-9]{2,32}$/;

export function StoreSettingsPage() {
  const {
    user,
    businesses,
    activeBusinessId,
    isDemo,
    setBusinesses,
  } = useAuthStore();

  const activeSummary = businesses.find((b) => b.id === activeBusinessId) ?? null;
  const isDemoSession =
    isDemo || user?.email.toLowerCase() === "demo@easybiz.in";
  const canEdit = activeSummary?.role === "owner" && !isDemoSession;

  const [detail, setDetail] = useState<BusinessDetail | null>(null);
  const [name, setName] = useState(activeSummary?.name ?? "");
  const [businessType, setBusinessType] = useState(
    activeSummary?.business_type ?? "retail_grocery"
  );
  const [address, setAddress] = useState(activeSummary?.address ?? "");
  const [gstin, setGstin] = useState(activeSummary?.gstin ?? "");
  const [upiId, setUpiId] = useState(
    activeSummary?.upi_id ?? (isDemoSession ? "sharma.kirana@okaxis" : "")
  );

  const [loading, setLoading] = useState(!activeSummary);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Counter Staff & Roles (OWNER only)
  const [staff, setStaff] = useState<StaffMember[]>([]);
  const [loadingStaff, setLoadingStaff] = useState(false);
  const [staffName, setStaffName] = useState("");
  const [staffEmail, setStaffEmail] = useState("");
  const [staffPassword, setStaffPassword] = useState("");
  const [staffPhone, setStaffPhone] = useState("");
  const [staffRole, setStaffRole] = useState<"cashier" | "manager">("cashier");
  const [invitingStaff, setInvitingStaff] = useState(false);
  const [revokingId, setRevokingId] = useState<string | null>(null);

  const loadDetail = useCallback(async () => {
    if (!activeBusinessId) return;
    setError(null);
    try {
      const bizDetail = await businessApi.getDetail(activeBusinessId);
      setDetail(bizDetail);
      setName(bizDetail.name);
      setBusinessType(bizDetail.business_type);
      setAddress(bizDetail.address ?? "");
      setGstin(bizDetail.gstin ?? "");
      setUpiId(
        bizDetail.upi_id ?? (isDemoSession ? "sharma.kirana@okaxis" : "")
      );
      if (bizDetail.role === "owner") {
        setLoadingStaff(true);
        try {
          const staffList = await businessApi.listStaff(activeBusinessId);
          setStaff(staffList);
        } finally {
          setLoadingStaff(false);
        }
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [activeBusinessId, isDemoSession]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail]);

  const handleInviteStaff = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeBusinessId || !canEdit) return;
    setError(null);
    setSuccessMsg(null);
    if (staffName.trim().length < 2) {
      setError("Staff name must be at least 2 characters.");
      return;
    }
    if (staffPassword.length < 4) {
      setError("Password or Counter PIN must be at least 4 characters/digits.");
      return;
    }
    setInvitingStaff(true);
    try {
      const created = await businessApi.inviteStaff(activeBusinessId, {
        name: staffName.trim(),
        email: staffEmail.trim(),
        password: staffPassword,
        phone: staffPhone.trim() || undefined,
        role: staffRole,
      });
      setStaffName("");
      setStaffEmail("");
      setStaffPassword("");
      setStaffPhone("");
      setStaff((prev) => {
        const filtered = prev.filter(
          (m) => m.membership_id !== created.membership_id
        );
        return [...filtered, created];
      });
      setSuccessMsg(
        `${created.name} (${created.role.toUpperCase()}) now has store access.`
      );
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setInvitingStaff(false);
    }
  };

  const handleRevokeStaff = async (member: StaffMember) => {
    if (!activeBusinessId || !canEdit) return;
    setRevokingId(member.membership_id);
    setError(null);
    setSuccessMsg(null);
    try {
      const updated = await businessApi.revokeStaff(
        activeBusinessId,
        member.membership_id
      );
      setStaff((prev) =>
        prev.map((m) =>
          m.membership_id === updated.membership_id ? updated : m
        )
      );
      setSuccessMsg(`Revoked store access for ${member.name}.`);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setRevokingId(null);
    }
  };

  const handleSave = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeBusinessId || !canEdit) return;
    setError(null);
    setSuccessMsg(null);

    const trimmedName = name.trim();
    if (trimmedName.length < 2) {
      setError("Business Name must be at least 2 characters.");
      return;
    }

    const cleanGstin = gstin.trim().toUpperCase();
    if (cleanGstin && !GSTIN_REGEX.test(cleanGstin)) {
      setError("GSTIN must be a valid 15-character Indian GSTIN.");
      return;
    }

    const cleanUpi = upiId.trim().toLowerCase();
    if (cleanUpi && !UPI_ID_REGEX.test(cleanUpi)) {
      setError("UPI ID must be a valid VPA handle (e.g. sharma.kirana@okaxis).");
      return;
    }

    setSaving(true);
    try {
      const updated = await businessApi.update(activeBusinessId, {
        name: trimmedName,
        business_type: businessType,
        address: address.trim() || null,
        gstin: cleanGstin || null,
        upi_id: cleanUpi || null,
      });
      setDetail(updated);
      const refreshedList = await businessApi.list();
      setBusinesses(refreshedList);
      setSuccessMsg("Store settings updated successfully.");
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const stateHint =
    INDIAN_STATES.find((st) =>
      (address || "").toLowerCase().includes(st.split(" (")[0].toLowerCase())
    ) ?? address;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-extrabold tracking-tight text-[#24123A] sm:text-2xl">
            Store Settings
          </h2>
          <p className="text-sm text-slate-600">
            Business identity, GST registration, branch details, and owner profile
          </p>
        </div>

        <span
          className={`inline-flex items-center gap-1.5 self-start rounded-full px-3 py-1 text-xs font-bold ${
            isDemoSession
              ? "bg-amber-100 text-amber-900"
              : "bg-emerald-50 text-emerald-700"
          }`}
        >
          {isDemoSession ? (
            <>
              <Lock className="h-3.5 w-3.5" />
              Isolated Demo Store (Read-Only)
            </>
          ) : (
            <>
              <ShieldCheck className="h-3.5 w-3.5" />
              Role: {(activeSummary?.role ?? "owner").toUpperCase()}
            </>
          )}
        </span>
      </div>

      {isDemoSession && (
        <div className="rounded-2xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs font-medium text-amber-900">
          You are exploring the isolated demo workspace (
          <strong>Sharma Kirana &amp; General Store</strong>). Core store
          identity fields are read-only so every visitor gets a clean sample
          store. Sign up with your own account to customize your GSTIN and store
          details.
        </div>
      )}

      {!isDemoSession && activeSummary && activeSummary.role !== "owner" && (
        <div className="rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-xs font-medium text-slate-700">
          Store settings are view-only for{" "}
          <strong>{activeSummary.role}</strong> accounts. Only the store Owner
          can edit business profile or GSTIN.
        </div>
      )}

      {error && (
        <div className="rounded-2xl border border-[#FF5C8A]/40 bg-[#FF5C8A]/10 px-4 py-3 text-sm font-medium text-[#9F1239]">
          {error}
        </div>
      )}

      {successMsg && (
        <div className="flex items-center gap-2 rounded-2xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-semibold text-emerald-800">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          {successMsg}
        </div>
      )}

      {loading ? (
        <div className="h-64 animate-pulse rounded-3xl border border-[#24123A]/10 bg-white" />
      ) : (
        <div className="grid gap-6 lg:grid-cols-12">
          <form
            onSubmit={handleSave}
            className="space-y-5 rounded-3xl border border-[#24123A]/10 bg-white p-6 shadow-sm lg:col-span-7"
          >
            <div className="flex items-center gap-2.5 border-b border-slate-100 pb-4">
              <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#FFF4E0] text-[#24123A]">
                <Store className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-base font-extrabold text-[#24123A]">
                  Business &amp; GST Registration
                </h3>
                <p className="text-xs text-slate-500">
                  Used on POS receipts, tax invoices, and AI reports
                </p>
              </div>
            </div>

            <div>
              <label
                htmlFor="settings-biz-name"
                className="block text-xs font-bold uppercase tracking-wide text-slate-600"
              >
                Business Name
              </label>
              <input
                id="settings-biz-name"
                type="text"
                disabled={!canEdit}
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm font-semibold text-[#24123A] focus:border-[#24123A] focus:outline-none focus:ring-2 focus:ring-[#FFD76A] disabled:bg-slate-50 disabled:text-slate-600"
              />
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label
                  htmlFor="settings-biz-type"
                  className="block text-xs font-bold uppercase tracking-wide text-slate-600"
                >
                  Store Category
                </label>
                <select
                  id="settings-biz-type"
                  disabled={!canEdit}
                  value={businessType}
                  onChange={(e) => setBusinessType(e.target.value)}
                  className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm font-medium text-[#24123A] focus:border-[#24123A] focus:outline-none focus:ring-2 focus:ring-[#FFD76A] disabled:bg-slate-50 disabled:text-slate-600"
                >
                  {BUSINESS_TYPES.map((bt) => (
                    <option key={bt.value} value={bt.value}>
                      {bt.label}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label
                  htmlFor="settings-gstin"
                  className="block text-xs font-bold uppercase tracking-wide text-slate-600"
                >
                  GSTIN (15-Char)
                </label>
                <input
                  id="settings-gstin"
                  type="text"
                  maxLength={15}
                  disabled={!canEdit}
                  value={gstin}
                  onChange={(e) => setGstin(e.target.value.toUpperCase())}
                  placeholder="19AABCS1429B1Z5"
                  className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 font-mono text-sm font-semibold uppercase text-[#24123A] focus:border-[#24123A] focus:outline-none focus:ring-2 focus:ring-[#FFD76A] disabled:bg-slate-50 disabled:text-slate-600"
                />
              </div>
            </div>

            <div>
              <label
                htmlFor="settings-upi-id"
                className="block text-xs font-bold uppercase tracking-wide text-slate-600"
              >
                Store UPI ID (For Quick POS QR)
              </label>
              <div className="relative mt-1.5">
                <QrCode className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
                <input
                  id="settings-upi-id"
                  type="text"
                  maxLength={120}
                  disabled={!canEdit}
                  value={upiId}
                  onChange={(e) => setUpiId(e.target.value.toLowerCase())}
                  placeholder="sharma.kirana@okaxis"
                  className="w-full rounded-xl border border-slate-300 bg-white py-2.5 pl-10 pr-3.5 font-mono text-sm font-semibold text-[#24123A] placeholder:text-slate-400 focus:border-[#24123A] focus:outline-none focus:ring-2 focus:ring-[#FFD76A] disabled:bg-slate-50 disabled:text-slate-600"
                />
              </div>
              <p className="mt-1 text-xs text-slate-500">
                Encodes live payment QR codes in Quick POS (`upi://pay?pa=...`).
              </p>
            </div>

            <div>
              <label
                htmlFor="settings-address"
                className="block text-xs font-bold uppercase tracking-wide text-slate-600"
              >
                State (for GST) &amp; Store Address
              </label>
              <div className="relative mt-1.5">
                <MapPin className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
                <input
                  id="settings-address"
                  type="text"
                  disabled={!canEdit}
                  value={address}
                  onChange={(e) => setAddress(e.target.value)}
                  placeholder="West Bengal (19)"
                  className="w-full rounded-xl border border-slate-300 bg-white py-2.5 pl-10 pr-3.5 text-sm font-medium text-[#24123A] focus:border-[#24123A] focus:outline-none focus:ring-2 focus:ring-[#FFD76A] disabled:bg-slate-50 disabled:text-slate-600"
                />
              </div>
              {canEdit && (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {INDIAN_STATES.slice(0, 5).map((st) => (
                    <button
                      key={st}
                      type="button"
                      onClick={() => setAddress(st)}
                      className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-[11px] font-medium text-slate-600 hover:bg-[#FFF4E0] hover:text-[#24123A]"
                    >
                      {st}
                    </button>
                  ))}
                </div>
              )}
              {stateHint && (
                <p className="mt-1 text-xs text-slate-500">
                  GST State / Location: <span className="font-semibold">{stateHint}</span>
                </p>
              )}
            </div>

            <div className="grid grid-cols-2 gap-4 rounded-2xl bg-[#FFFDF7] p-3.5 text-xs">
              <div>
                <p className="font-semibold uppercase tracking-wide text-slate-400">
                  Currency
                </p>
                <p className="mt-0.5 font-bold text-[#24123A]">
                  {detail?.currency ?? activeSummary?.currency ?? "INR"} (₹)
                </p>
              </div>
              <div>
                <p className="font-semibold uppercase tracking-wide text-slate-400">
                  Timezone
                </p>
                <p className="mt-0.5 font-bold text-[#24123A]">
                  {detail?.timezone ?? activeSummary?.timezone ?? "Asia/Kolkata"}
                </p>
              </div>
            </div>

            {canEdit && (
              <button
                type="submit"
                disabled={saving}
                className="inline-flex items-center gap-2 rounded-xl bg-[#24123A] px-5 py-2.5 text-sm font-bold text-white shadow-sm transition hover:bg-[#3A2159] disabled:opacity-60"
              >
                <Save className="h-4 w-4 text-[#FFD76A]" />
                {saving ? "Saving changes..." : "Save Store Settings"}
              </button>
            )}
          </form>

          <div className="space-y-5 lg:col-span-5">
            <section className="rounded-3xl border border-[#24123A]/10 bg-white p-6 shadow-sm">
              <div className="flex items-center gap-2.5 border-b border-slate-100 pb-4">
                <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#2EC4A6]/15 text-[#147A65]">
                  <User className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="text-base font-extrabold text-[#24123A]">
                    Owner &amp; Account Details
                  </h3>
                  <p className="text-xs text-slate-500">
                    Active workspace credentials
                  </p>
                </div>
              </div>

              <dl className="mt-4 space-y-3 text-sm">
                <div className="flex items-center justify-between gap-2">
                  <dt className="text-slate-500">Account Holder</dt>
                  <dd className="font-bold text-[#24123A]">
                    {user?.name ?? "Store Owner"}
                  </dd>
                </div>
                <div className="flex items-center justify-between gap-2">
                  <dt className="text-slate-500">Email</dt>
                  <dd className="font-mono text-xs font-semibold text-slate-700">
                    {user?.email ?? "—"}
                  </dd>
                </div>
                <div className="flex items-center justify-between gap-2">
                  <dt className="text-slate-500">Phone</dt>
                  <dd className="font-mono text-xs font-semibold text-slate-700">
                    {user?.phone ?? "Not provided"}
                  </dd>
                </div>
                <div className="flex items-center justify-between gap-2">
                  <dt className="text-slate-500">Workspace Role</dt>
                  <dd className="rounded-full bg-[#FFF4E0] px-2.5 py-0.5 text-xs font-bold uppercase text-[#24123A]">
                    {activeSummary?.role ?? "owner"}
                  </dd>
                </div>
              </dl>
            </section>

            <section className="rounded-3xl border border-[#24123A]/10 bg-white p-6 shadow-sm">
              <div className="flex items-center gap-2.5 border-b border-slate-100 pb-4">
                <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#24123A]/10 text-[#24123A]">
                  <Building2 className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="text-base font-extrabold text-[#24123A]">
                    Active Branches
                  </h3>
                  <p className="text-xs text-slate-500">
                    Registered counters &amp; godowns
                  </p>
                </div>
              </div>

              {detail?.branches && detail.branches.length > 0 ? (
                <ul className="mt-4 space-y-2.5">
                  {detail.branches.map((br) => (
                    <li
                      key={br.id}
                      className="rounded-2xl border border-slate-100 bg-[#FFFDF7] px-3.5 py-2.5 text-xs"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-bold text-[#24123A]">
                          {br.name}
                        </span>
                        {br.is_default && (
                          <span className="rounded-full bg-[#2EC4A6]/15 px-2 py-0.5 text-[10px] font-bold text-[#147A65]">
                            Default
                          </span>
                        )}
                      </div>
                      {br.address && (
                        <p className="mt-1 text-slate-500">{br.address}</p>
                      )}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-4 text-xs text-slate-500">
                  Main store branch is active.
                </p>
              )}
            </section>
          </div>
        </div>
      )}

      {/* Counter Staff & Roles (OWNER Only) */}
      {!loading && activeSummary?.role === "owner" && (
        <section className="rounded-3xl border border-[#24123A]/10 bg-white p-6 shadow-sm">
          <div className="flex flex-col gap-2 border-b border-slate-100 pb-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-center gap-2.5">
              <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#FFF4E0] text-[#24123A]">
                <Users className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-base font-extrabold text-[#24123A]">
                  Counter Staff &amp; Roles
                </h3>
                <p className="text-xs text-slate-500">
                  Create Cashier accounts for Counter POS (strictly blocked from Finance, Profit, Approvals &amp; Settings)
                </p>
              </div>
            </div>
            <span className="inline-flex items-center gap-1 self-start rounded-full bg-[#24123A]/5 px-2.5 py-1 text-[11px] font-bold text-[#24123A]">
              <ShieldCheck className="h-3.5 w-3.5 text-[#1F7A5A]" />
              OWNER Only
            </span>
          </div>

          <div className="mt-5 grid gap-6 lg:grid-cols-12">
            {/* Invite / Create Staff Form */}
            <form
              onSubmit={handleInviteStaff}
              className="space-y-3.5 rounded-2xl border border-slate-100 bg-[#FFFDF7] p-4 lg:col-span-5"
            >
              <div className="flex items-center gap-2">
                <UserPlus className="h-4 w-4 text-[#24123A]" />
                <h4 className="text-sm font-extrabold text-[#24123A]">
                  Add / Invite Staff Member
                </h4>
              </div>

              <div>
                <label className="block text-xs font-bold uppercase tracking-wide text-slate-600">
                  Staff Name *
                </label>
                <input
                  type="text"
                  required
                  disabled={!canEdit}
                  value={staffName}
                  onChange={(e) => setStaffName(e.target.value)}
                  placeholder="Ramesh Kumar"
                  className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm disabled:bg-slate-50"
                />
              </div>

              <div>
                <label className="block text-xs font-bold uppercase tracking-wide text-slate-600">
                  Login Email *
                </label>
                <input
                  type="email"
                  required
                  disabled={!canEdit}
                  value={staffEmail}
                  onChange={(e) => setStaffEmail(e.target.value)}
                  placeholder="cashier@yourstore.in"
                  className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm disabled:bg-slate-50"
                />
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="block text-xs font-bold uppercase tracking-wide text-slate-600">
                    Password / PIN *
                  </label>
                  <input
                    type="password"
                    required
                    minLength={4}
                    disabled={!canEdit}
                    value={staffPassword}
                    onChange={(e) => setStaffPassword(e.target.value)}
                    placeholder="4+ digits or password"
                    className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm disabled:bg-slate-50"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold uppercase tracking-wide text-slate-600">
                    Phone (optional)
                  </label>
                  <input
                    type="text"
                    disabled={!canEdit}
                    value={staffPhone}
                    onChange={(e) => setStaffPhone(e.target.value)}
                    placeholder="+91 98765 43210"
                    className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm disabled:bg-slate-50"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-bold uppercase tracking-wide text-slate-600">
                  Access Role *
                </label>
                <select
                  disabled={!canEdit}
                  value={staffRole}
                  onChange={(e) =>
                    setStaffRole(e.target.value as "cashier" | "manager")
                  }
                  className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-[#24123A] disabled:bg-slate-50"
                >
                  <option value="cashier">
                    CASHIER — Quick POS, Customers &amp; Read-only Stock
                  </option>
                  <option value="manager">
                    MANAGER — Inventory, Billing, Suppliers &amp; Approvals
                  </option>
                </select>
              </div>

              {canEdit ? (
                <button
                  type="submit"
                  disabled={invitingStaff}
                  className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-[#24123A] px-4 py-2.5 text-sm font-bold text-white shadow-sm transition hover:bg-[#3A2159] disabled:opacity-60"
                >
                  <UserPlus className="h-4 w-4 text-[#FFD76A]" />
                  {invitingStaff ? "Creating account..." : "Create Staff Account"}
                </button>
              ) : (
                <p className="rounded-xl bg-amber-50 px-3 py-2 text-xs font-medium text-amber-900">
                  Staff account creation is disabled on the shared Demo Store. Sign up with your own store account to add Cashiers &amp; Managers.
                </p>
              )}
            </form>

            {/* Staff Roster Table */}
            <div className="lg:col-span-7">
              <h4 className="mb-3 text-sm font-extrabold text-[#24123A]">
                Store Staff Roster ({staff.filter((s) => s.is_active).length} active)
              </h4>
              {loadingStaff ? (
                <div className="h-32 animate-pulse rounded-2xl bg-slate-50" />
              ) : staff.length === 0 ? (
                <p className="rounded-2xl border border-slate-100 bg-slate-50 p-5 text-xs text-slate-500">
                  No staff members found.
                </p>
              ) : (
                <div className="divide-y divide-slate-100 rounded-2xl border border-slate-200">
                  {staff.map((member) => (
                    <div
                      key={member.membership_id}
                      className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-sm"
                    >
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-bold text-[#24123A]">
                            {member.name}
                          </span>
                          <span
                            className={`rounded-full px-2 py-0.5 text-[10px] font-extrabold uppercase ${
                              member.role === "owner"
                                ? "bg-[#24123A] text-[#FFD76A]"
                                : member.role === "manager"
                                  ? "bg-blue-50 text-blue-700"
                                  : "bg-emerald-50 text-emerald-700"
                            }`}
                          >
                            {member.role}
                          </span>
                          {!member.is_active && (
                            <span className="rounded-full bg-red-50 px-2 py-0.5 text-[10px] font-bold text-red-700">
                              Revoked
                            </span>
                          )}
                        </div>
                        <p className="mt-0.5 truncate font-mono text-xs text-slate-500">
                          {member.email}
                          {member.phone ? ` · ${member.phone}` : ""}
                        </p>
                      </div>

                      {member.role !== "owner" && member.is_active && canEdit && (
                        <button
                          type="button"
                          disabled={revokingId === member.membership_id}
                          onClick={() => handleRevokeStaff(member)}
                          className="inline-flex items-center gap-1.5 rounded-xl border border-red-200 bg-red-50 px-3 py-1.5 text-xs font-bold text-red-700 transition hover:bg-red-100 disabled:opacity-50"
                        >
                          <UserX className="h-3.5 w-3.5" />
                          {revokingId === member.membership_id
                            ? "Revoking..."
                            : "Revoke"}
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
