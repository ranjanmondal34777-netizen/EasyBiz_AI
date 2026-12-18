import {
  CheckCircle2,
  Megaphone,
  PackageCheck,
  ShieldCheck,
  X,
  XCircle,
} from "lucide-react";
import { FormEvent, useCallback, useEffect, useState } from "react";

import { ModalPortal } from "../../components/common/ModalPortal";
import { approvalsApi, extractErrorMessage } from "../../services/apiClient";
import { useAuthStore } from "../../stores/authStore";
import {
  getTabCache,
  useDashboardCacheStore,
} from "../../stores/dashboardCacheStore";
import type { AgentApproval, NotificationEvent } from "../../types/api";
import { formatDateTimeIST, formatINR } from "../../utils/format";

interface ApprovalsPageProps {
  onApprovalsChanged?: () => void;
}

export function ApprovalsPage({ onApprovalsChanged }: ApprovalsPageProps) {
  const { activeBusinessId, businesses } = useAuthStore();
  const setTabCache = useDashboardCacheStore((s) => s.setTabCache);
  const initialCache = getTabCache(activeBusinessId, "approvals");

  const activeBiz = businesses.find((b) => b.id === activeBusinessId);
  const canReview =
    activeBiz?.role === "owner" || activeBiz?.role === "manager";

  const [tab, setTab] = useState<"pending" | "history">("pending");
  const [approvals, setApprovals] = useState<AgentApproval[]>(
    initialCache?.approvals ?? []
  );
  const [notifications, setNotifications] = useState<NotificationEvent[]>(
    initialCache?.notifications ?? []
  );
  const [loading, setLoading] = useState(!initialCache);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  // Reject modal
  const [rejectTarget, setRejectTarget] = useState<AgentApproval | null>(null);
  const [rejectNotes, setRejectNotes] = useState("");

  const loadData = useCallback(async () => {
    if (!activeBusinessId) return;
    const cached = getTabCache(activeBusinessId, "approvals");
    if (cached) {
      setApprovals(cached.approvals);
      setNotifications(cached.notifications);
      setLoading(false);
    } else {
      setLoading(true);
    }
    setError(null);
    try {
      const [allApprovals, logs] = await Promise.all([
        approvalsApi.list(),
        approvalsApi.listNotifications(),
      ]);
      setApprovals(allApprovals);
      setNotifications(logs);
      setTabCache(activeBusinessId, "approvals", {
        approvals: allApprovals,
        notifications: logs,
      });
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [activeBusinessId, setTabCache]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleApprove = async (approval: AgentApproval) => {
    setBusyId(approval.id);
    setError(null);
    setSuccessMsg(null);
    try {
      const updated = await approvalsApi.approve(approval.id);
      setSuccessMsg(
        `Approved & executed: ${updated.title} (${updated.executed_entity_type ?? "completed"}).`
      );
      await loadData();
      onApprovalsChanged?.();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusyId(null);
    }
  };

  const handleReject = async (e: FormEvent) => {
    e.preventDefault();
    if (!rejectTarget) return;
    setBusyId(rejectTarget.id);
    setError(null);
    try {
      await approvalsApi.reject(
        rejectTarget.id,
        rejectNotes.trim() || undefined
      );
      setRejectTarget(null);
      setRejectNotes("");
      setSuccessMsg("Proposal rejected.");
      await loadData();
      onApprovalsChanged?.();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusyId(null);
    }
  };

  const pendingList = approvals.filter((a) => a.status === "pending");
  const historyList = approvals.filter((a) => a.status !== "pending");

  const renderProposalPreview = (approval: AgentApproval) => {
    const p = approval.proposed_payload as Record<string, unknown>;
    if (approval.action_type === "create_purchase_order") {
      const items = (p.items as Array<Record<string, unknown>> | undefined) ?? [];
      const supplierObj = p.supplier as Record<string, unknown> | undefined;
      const supplierName = String(
        p.supplier_name ??
          p.supplierName ??
          supplierObj?.name ??
          p.vendor_name ??
          "—"
      );

      const resolvedItems = items.map((it) => {
        const qty = Number(it.quantity ?? it.qty ?? 0);
        const unitCost = Number(it.unit_cost ?? it.unitCost ?? it.cost ?? 0);
        const taxRate = Number(it.tax_rate ?? it.taxRate ?? 0);
        const rawLineTotal = Number(it.line_total ?? it.lineTotal ?? 0);
        const safeQty = Number.isFinite(qty) ? qty : 0;
        const safeUnitCost = Number.isFinite(unitCost) ? unitCost : 0;
        const safeTaxRate = Number.isFinite(taxRate) ? taxRate : 0;
        const lineTotal =
          Number.isFinite(rawLineTotal) && rawLineTotal > 0
            ? rawLineTotal
            : safeQty * safeUnitCost * (1 + safeTaxRate / 100);
        const productName = String(
          it.product_name ??
            it.productName ??
            it.name ??
            it.sku ??
            "Unnamed SKU"
        );
        return {
          productName,
          sku: it.sku ? String(it.sku) : null,
          quantity: safeQty,
          unit: String(it.unit ?? ""),
          unitCost: safeUnitCost,
          taxRate: safeTaxRate,
          lineTotal,
        };
      });

      const computedEstimatedTotal = resolvedItems.reduce(
        (sum, row) => sum + row.lineTotal,
        0
      );
      const rawEstimated = Number(p.estimated_total ?? p.estimatedTotal ?? 0);
      const estimatedTotal =
        Number.isFinite(rawEstimated) && rawEstimated > 0
          ? rawEstimated
          : computedEstimatedTotal;

      return (
        <div className="mt-3 space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
          <div className="flex flex-wrap justify-between gap-2">
            <span className="font-semibold text-slate-800">
              Supplier: {supplierName}
            </span>
            <span className="font-bold text-brand-700">
              Estimated Total: {formatINR(estimatedTotal)}
            </span>
          </div>
          {resolvedItems.length > 0 && (
            <div className="overflow-x-auto">
              <table className="min-w-full text-left text-[11px]">
                <thead className="text-slate-500">
                  <tr>
                    <th className="py-1 pr-3">Product</th>
                    <th className="py-1 pr-3 text-right">Qty</th>
                    <th className="py-1 pr-3 text-right">Unit Cost</th>
                    <th className="py-1 pr-3 text-right">GST</th>
                    <th className="py-1 text-right">Line Total (incl. GST)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200/70">
                  {resolvedItems.map((it, idx) => (
                    <tr key={idx}>
                      <td className="py-1 pr-3 font-medium text-slate-800">
                        <span>{it.productName}</span>
                        {it.sku && it.sku !== it.productName && (
                          <span className="ml-1.5 text-[10px] text-slate-400">
                            ({it.sku})
                          </span>
                        )}
                      </td>
                      <td className="py-1 pr-3 text-right tabular-nums">
                        {it.quantity} {it.unit}
                      </td>
                      <td className="py-1 pr-3 text-right tabular-nums">
                        {formatINR(it.unitCost)}
                      </td>
                      <td className="py-1 pr-3 text-right tabular-nums text-slate-500">
                        {it.taxRate}%
                      </td>
                      <td className="py-1 text-right font-semibold tabular-nums">
                        {formatINR(it.lineTotal)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      );
    }

    if (approval.action_type === "send_marketing_campaign") {
      return (
        <div className="mt-3 space-y-1.5 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
          <div className="flex justify-between text-slate-600">
            <span>Channel: {String(p.channel ?? "whatsapp_simulated")}</span>
            <span className="font-semibold text-slate-900">
              Recipients: {String(p.recipient_count ?? 0)} customer(s)
            </span>
          </div>
          <p className="rounded border border-slate-200 bg-white p-2.5 italic text-slate-800">
            &ldquo;{String(p.message_body ?? approval.summary)}&rdquo;
          </p>
        </div>
      );
    }

    return null;
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold text-slate-900 sm:text-2xl">
            Human-in-the-Loop Approvals
          </h2>
          <p className="text-sm text-slate-500">
            Consequential AI proposals require explicit Owner/Manager approval
            before execution
          </p>
        </div>

        <div className="flex w-full rounded-lg border border-slate-200 bg-white p-1 sm:inline-flex sm:w-auto">
          <button
            type="button"
            onClick={() => setTab("pending")}
            className={`flex-1 rounded-md px-3.5 py-1.5 text-center text-sm font-medium transition sm:flex-initial ${
              tab === "pending"
                ? "bg-brand-600 text-white"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Pending ({pendingList.length})
          </button>
          <button
            type="button"
            onClick={() => setTab("history")}
            className={`flex-1 rounded-md px-3.5 py-1.5 text-center text-sm font-medium transition sm:flex-initial ${
              tab === "history"
                ? "bg-brand-600 text-white"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            History ({historyList.length})
          </button>
        </div>
      </div>

      {!canReview && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-800">
          Your role ({activeBiz?.role}) can view proposals; only an{" "}
          <strong>Owner</strong> or <strong>Manager</strong> can approve or
          reject them.
        </div>
      )}

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}
      {successMsg && (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-medium text-emerald-800">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          {successMsg}
        </div>
      )}

      {loading ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          Loading approvals...
        </div>
      ) : tab === "pending" ? (
        pendingList.length === 0 ? (
          <div className="rounded-xl border border-slate-200 bg-white p-10 text-center">
            <ShieldCheck className="mx-auto h-10 w-10 text-emerald-500" />
            <p className="mt-2 text-sm font-semibold text-slate-800">
              No pending AI proposals
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Run &ldquo;Draft Low-Stock PO&rdquo; or &ldquo;Draft Customer
              Retention Offer&rdquo; in AI Assistant to generate proposals.
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            {pendingList.map((appr) => (
              <div
                key={appr.id}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="inline-flex items-center gap-1 rounded bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-800">
                        {appr.action_type === "create_purchase_order" ? (
                          <PackageCheck className="h-3.5 w-3.5" />
                        ) : (
                          <Megaphone className="h-3.5 w-3.5" />
                        )}
                        {appr.action_type.replace(/_/g, " ")}
                      </span>
                      <span className="text-xs text-slate-400">
                        by {appr.requested_by_agent} ·{" "}
                        {formatDateTimeIST(appr.created_at)}
                      </span>
                    </div>
                    <h3 className="mt-1.5 text-base font-bold text-slate-900">
                      {appr.title}
                    </h3>
                    <p className="mt-0.5 text-sm text-slate-600">
                      {appr.summary}
                    </p>
                  </div>

                  {canReview && (
                    <div className="flex shrink-0 items-center gap-2">
                      <button
                        type="button"
                        disabled={busyId === appr.id}
                        onClick={() => {
                          setRejectTarget(appr);
                          setRejectNotes("");
                        }}
                        className="inline-flex items-center gap-1 rounded-lg border border-red-200 px-3 py-2 text-xs font-semibold text-red-700 hover:bg-red-50 disabled:opacity-50"
                      >
                        <XCircle className="h-4 w-4" />
                        Reject
                      </button>
                      <button
                        type="button"
                        disabled={busyId === appr.id}
                        onClick={() => handleApprove(appr)}
                        className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                      >
                        <CheckCircle2 className="h-4 w-4" />
                        {busyId === appr.id
                          ? "Executing..."
                          : "Approve & Execute"}
                      </button>
                    </div>
                  )}
                </div>

                {renderProposalPreview(appr)}
              </div>
            ))}
          </div>
        )
      ) : (
        <div className="space-y-5">
          <div className="space-y-3">
            {historyList.length === 0 ? (
              <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
                No reviewed approvals yet.
              </div>
            ) : (
              historyList.map((appr) => (
                <div
                  key={appr.id}
                  className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <p className="text-sm font-bold text-slate-900">
                        {appr.title}
                      </p>
                      <p className="text-xs text-slate-500">
                        {appr.summary}
                        {appr.review_notes ? ` · Note: ${appr.review_notes}` : ""}
                      </p>
                    </div>
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-xs font-semibold capitalize ${
                        appr.status === "executed"
                          ? "bg-emerald-50 text-emerald-700"
                          : "bg-red-50 text-red-700"
                      }`}
                    >
                      {appr.status}
                    </span>
                  </div>
                </div>
              ))
            )}
          </div>

          {notifications.length > 0 && (
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="mb-3 text-sm font-bold text-slate-900">
                Simulated Outbound Dispatches ({notifications.length})
              </h3>
              <div className="space-y-2 text-xs">
                {notifications.map((n) => (
                  <div
                    key={n.id}
                    className="rounded-lg border border-slate-100 bg-slate-50 p-3"
                  >
                    <div className="flex justify-between font-semibold text-slate-800">
                      <span>{n.subject}</span>
                      <span className="uppercase text-brand-700">
                        {n.channel} · {n.recipient_count} recipient(s)
                      </span>
                    </div>
                    <p className="mt-1 text-slate-600">{n.message_body}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Reject Modal */}
      {rejectTarget && (
        <ModalPortal>
          <div className="fixed inset-0 z-[100] !m-0 flex items-center justify-center bg-slate-900/50 backdrop-blur-[2px] p-4">
            <div className="relative z-[101] max-h-[90vh] w-full max-w-md overflow-y-auto rounded-xl bg-white p-6 shadow-xl">
            <div className="mb-3 flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">
                Reject Proposal
              </h3>
              <button
                type="button"
                onClick={() => setRejectTarget(null)}
                className="rounded p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleReject} className="space-y-3">
              <p className="text-xs text-slate-600">{rejectTarget.title}</p>
              <textarea
                rows={3}
                value={rejectNotes}
                onChange={(e) => setRejectNotes(e.target.value)}
                placeholder="Optional reason for rejecting..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setRejectTarget(null)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={busyId === rejectTarget.id}
                  className="rounded-lg bg-red-600 px-4 py-2 text-sm font-semibold text-white hover:bg-red-700"
                >
                  Confirm Reject
                </button>
              </div>
            </form>
          </div>
        </div>
        </ModalPortal>
      )}
    </div>
  );
}
