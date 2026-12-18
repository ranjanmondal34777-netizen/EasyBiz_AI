import {
  BookOpen,
  CheckCircle2,
  IndianRupee,
  MessageCircle,
  Plus,
  Scale,
} from "lucide-react";
import { FormEvent, useCallback, useEffect, useState } from "react";

import { extractErrorMessage, financeApi } from "../../services/apiClient";
import { useAuthStore } from "../../stores/authStore";
import {
  getTabCache,
  useDashboardCacheStore,
} from "../../stores/dashboardCacheStore";
import type {
  Account,
  Expense,
  FinancialReportSummary,
  InvoicePaymentMethod,
  JournalEntry,
} from "../../types/api";
import { formatINR } from "../../utils/format";
import { openWhatsAppPaymentReminder } from "../../utils/whatsapp";
import { CustomerKhataDrawer } from "../customers/CustomerKhataDrawer";

export function FinancePage() {
  const { activeBusinessId, businesses, user, isDemo } = useAuthStore();
  const activeBusiness =
    businesses.find((b) => b.id === activeBusinessId) ?? null;
  const isDemoSession =
    isDemo || user?.email.toLowerCase() === "demo@easybiz.in";
  const storeUpiId =
    activeBusiness?.upi_id || (isDemoSession ? "sharma.kirana@okaxis" : null);
  const setTabCache = useDashboardCacheStore((s) => s.setTabCache);
  const initialCache = getTabCache(activeBusinessId, "finance");

  const [tab, setTab] = useState<"expenses" | "receivables" | "ledger">(
    "expenses"
  );
  const [khataCustomerId, setKhataCustomerId] = useState<string | null>(null);
  const [accounts, setAccounts] = useState<Account[]>(
    initialCache?.accounts ?? []
  );
  const [expenses, setExpenses] = useState<Expense[]>(
    initialCache?.expenses ?? []
  );
  const [journalEntries, setJournalEntries] = useState<JournalEntry[]>(
    initialCache?.journalEntries ?? []
  );
  const [report, setReport] = useState<FinancialReportSummary | null>(
    initialCache?.report ?? null
  );

  const [loading, setLoading] = useState(!initialCache);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Quick Expense form
  const [vendorName, setVendorName] = useState("");
  const [amount, setAmount] = useState("");
  const [taxAmount, setTaxAmount] = useState("0.00");
  const [method, setMethod] = useState<InvoicePaymentMethod>("upi");
  const [expenseAccountId, setExpenseAccountId] = useState("");
  const [notes, setNotes] = useState("");
  const [savingExpense, setSavingExpense] = useState(false);

  const loadData = useCallback(async () => {
    if (!activeBusinessId) return;
    const cached = getTabCache(activeBusinessId, "finance");
    if (cached) {
      setAccounts(cached.accounts);
      setExpenses(cached.expenses);
      setJournalEntries(cached.journalEntries);
      setReport(cached.report);
      setLoading(false);
    } else {
      setLoading(true);
    }
    setError(null);
    try {
      const [acctList, expList, jeList, summary] = await Promise.all([
        financeApi.listAccounts(),
        financeApi.listExpenses(),
        financeApi.listJournalEntries(),
        financeApi.getReportSummary(),
      ]);
      setAccounts(acctList);
      setExpenses(expList);
      setJournalEntries(jeList);
      setReport(summary);
      setTabCache(activeBusinessId, "finance", {
        accounts: acctList,
        expenses: expList,
        journalEntries: jeList,
        report: summary,
      });

      const defaultExp = acctList.find((a) => a.code === "5002");
      if (!expenseAccountId && defaultExp) {
        setExpenseAccountId(defaultExp.id);
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [activeBusinessId, expenseAccountId, setTabCache]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleRecordExpense = async (e: FormEvent) => {
    e.preventDefault();
    setSavingExpense(true);
    setError(null);
    setSuccessMsg(null);
    try {
      await financeApi.createExpense({
        vendor_name: vendorName,
        amount,
        tax_amount: taxAmount || "0.00",
        payment_method: method,
        expense_account_id: expenseAccountId || null,
        notes: notes.trim() || undefined,
      });
      setVendorName("");
      setAmount("");
      setTaxAmount("0.00");
      setNotes("");
      setSuccessMsg("Expense recorded and posted to double-entry ledger.");
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSavingExpense(false);
    }
  };

  const expenseAccounts = accounts.filter((a) => a.account_type === "expense");

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold text-slate-900 sm:text-2xl">
            Finance & Double-Entry Ledger
          </h2>
          <p className="text-sm text-slate-500">
            Expenses, receivables aging, Chart of Accounts, P&amp;L, and GST summary
          </p>
        </div>

        <div className="flex w-full flex-wrap gap-1 rounded-lg border border-slate-200 bg-white p-1 sm:inline-flex sm:w-auto">
          <button
            type="button"
            onClick={() => setTab("expenses")}
            className={`flex-1 rounded-md px-2.5 py-1.5 text-center text-xs font-medium transition sm:flex-initial sm:px-3 sm:text-sm ${
              tab === "expenses"
                ? "bg-brand-600 text-white"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Expenses
          </button>
          <button
            type="button"
            onClick={() => setTab("receivables")}
            className={`flex-1 rounded-md px-2.5 py-1.5 text-center text-xs font-medium transition sm:flex-initial sm:px-3 sm:text-sm ${
              tab === "receivables"
                ? "bg-brand-600 text-white"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Receivables (
            {(report?.receivables.open_invoices_count ?? 0) +
              (report?.receivables.khata_customers?.filter(
                (k) => Number(k.pos_credit_balance) > 0
              ).length ?? 0)}
            )
          </button>
          <button
            type="button"
            onClick={() => setTab("ledger")}
            className={`flex-1 rounded-md px-2.5 py-1.5 text-center text-xs font-medium transition sm:flex-initial sm:px-3 sm:text-sm ${
              tab === "ledger"
                ? "bg-brand-600 text-white"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Ledger & Reports
          </button>
        </div>
      </div>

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

      {tab === "expenses" && (
        <div className="grid gap-5 lg:grid-cols-12">
          {/* Quick Expense Logger */}
          <form
            onSubmit={handleRecordExpense}
            className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-4"
          >
            <h3 className="flex items-center gap-2 text-base font-bold text-slate-900">
              <Plus className="h-4 w-4 text-brand-600" />
              Log Expense
            </h3>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Vendor / Payee *
              </label>
              <input
                type="text"
                required
                value={vendorName}
                onChange={(e) => setVendorName(e.target.value)}
                placeholder="Rent / Electricity / Transport"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Amount (₹) *
                </label>
                <input
                  type="number"
                  step="0.01"
                  min="0.01"
                  required
                  value={amount}
                  onChange={(e) => setAmount(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Tax Included (₹)
                </label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  value={taxAmount}
                  onChange={(e) => setTaxAmount(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Expense Account
              </label>
              <select
                value={expenseAccountId}
                onChange={(e) => setExpenseAccountId(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                {expenseAccounts.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.code} · {a.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Paid Via
              </label>
              <select
                value={method}
                onChange={(e) =>
                  setMethod(e.target.value as InvoicePaymentMethod)
                }
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="upi">UPI (Bank Account)</option>
                <option value="bank_transfer">Bank Transfer</option>
                <option value="cash">Cash in Hand</option>
                <option value="card">Card</option>
                <option value="cheque">Cheque</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Notes
              </label>
              <input
                type="text"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <button
              type="submit"
              disabled={savingExpense}
              className="w-full rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-60"
            >
              {savingExpense ? "Posting..." : "Record Expense"}
            </button>
          </form>

          {/* Expense History */}
          <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm lg:col-span-8">
            {loading ? (
              <div className="p-8 text-center text-sm text-slate-500">
                Loading expenses...
              </div>
            ) : expenses.length === 0 ? (
              <div className="p-10 text-center text-sm text-slate-500">
                No expenses recorded yet.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
                  <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-3">Date</th>
                      <th className="px-4 py-3">Vendor</th>
                      <th className="px-4 py-3">Account</th>
                      <th className="px-4 py-3">Paid From</th>
                      <th className="px-4 py-3 text-right">Amount</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {expenses.map((exp) => (
                      <tr key={exp.id} className="hover:bg-slate-50/60">
                        <td className="px-4 py-3 text-xs text-slate-500">
                          {exp.expense_date}
                        </td>
                        <td className="px-4 py-3 font-medium text-slate-900">
                          {exp.vendor_name}
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-600">
                          {exp.expense_account_name}
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-600">
                          {exp.paid_from_account_name}
                        </td>
                        <td className="px-4 py-3 text-right font-semibold text-slate-900">
                          {formatINR(exp.amount)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {tab === "receivables" && report && (
        <div className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <p className="text-xs font-semibold uppercase text-slate-400">
                Total Outstanding
              </p>
              <p className="mt-1 text-2xl font-bold text-slate-900">
                {formatINR(report.receivables.total_outstanding)}
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <p className="text-xs font-semibold uppercase text-slate-400">
                Overdue Invoices
              </p>
              <p className="mt-1 text-2xl font-bold text-red-600">
                {formatINR(report.receivables.overdue_amount)}
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <p className="text-xs font-semibold uppercase text-slate-400">
                Active Khata &amp; Invoices
              </p>
              <p className="mt-1 text-2xl font-bold text-slate-900">
                {report.receivables.khata_customers?.length ??
                  report.receivables.open_invoices_count}
              </p>
            </div>
          </div>

          {/* Customer Khata Dues (Udhaar + Invoices) */}
          {report.receivables.khata_customers &&
            report.receivables.khata_customers.length > 0 && (
              <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
                <div className="border-b border-slate-100 px-4 py-3">
                  <h3 className="text-sm font-extrabold text-[#24123A]">
                    Customer Khata Balances
                  </h3>
                  <p className="text-xs text-slate-500">
                    Record partial/full payments or send 1-click WhatsApp
                    reminders
                  </p>
                </div>
                <div className="overflow-x-auto">
                  <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
                    <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                      <tr>
                        <th className="px-4 py-3">Customer</th>
                        <th className="px-4 py-3 text-right">POS Udhaar</th>
                        <th className="px-4 py-3 text-right">Invoice Due</th>
                        <th className="px-4 py-3 text-right">
                          Total Pending
                        </th>
                        <th className="px-4 py-3 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {report.receivables.khata_customers.map((kc) => (
                        <tr key={kc.customer_id} className="hover:bg-slate-50">
                          <td className="px-4 py-3">
                            <p className="font-semibold text-slate-900">
                              {kc.customer_name}
                            </p>
                            <p className="text-xs text-slate-500">
                              {kc.customer_phone ?? "No phone"}
                            </p>
                          </td>
                          <td className="px-4 py-3 text-right tabular-nums text-slate-700">
                            {formatINR(kc.pos_credit_balance)}
                          </td>
                          <td className="px-4 py-3 text-right tabular-nums text-slate-700">
                            {formatINR(kc.invoice_due_balance)}
                          </td>
                          <td className="px-4 py-3 text-right font-extrabold tabular-nums text-[#9F1239]">
                            {formatINR(kc.total_outstanding)}
                          </td>
                          <td className="px-4 py-3 text-right">
                            <div className="inline-flex items-center gap-2">
                              <button
                                type="button"
                                onClick={() =>
                                  setKhataCustomerId(kc.customer_id)
                                }
                                className="inline-flex items-center gap-1 rounded-lg bg-[#24123A] px-2.5 py-1.5 text-xs font-bold text-white hover:bg-[#3A2159]"
                              >
                                <BookOpen className="h-3.5 w-3.5 text-[#FFD76A]" />
                                Record Payment
                              </button>
                              <button
                                type="button"
                                onClick={() =>
                                  openWhatsAppPaymentReminder({
                                    customerName: kc.customer_name,
                                    customerPhone: kc.customer_phone,
                                    pendingAmount: kc.total_outstanding,
                                    storeName: activeBusiness?.name,
                                    storeUpiId,
                                  })
                                }
                                className="inline-flex items-center gap-1 rounded-lg bg-[#1F7A5A] px-2.5 py-1.5 text-xs font-bold text-white hover:bg-[#176047]"
                              >
                                <MessageCircle className="h-3.5 w-3.5" />
                                WhatsApp Reminder
                              </button>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

          <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
            {report.receivables.items.length === 0 ? (
              <div className="p-8 text-center text-sm text-slate-500">
                All finalized invoices are settled!
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
                  <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-3">Invoice #</th>
                      <th className="px-4 py-3">Customer</th>
                      <th className="px-4 py-3">Due Date</th>
                      <th className="px-4 py-3 text-right">Grand Total</th>
                      <th className="px-4 py-3 text-right">Balance Due</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {report.receivables.items.map((item) => (
                      <tr key={item.invoice_id}>
                        <td className="px-4 py-3 font-mono text-xs font-semibold text-slate-900">
                          {item.invoice_number}
                        </td>
                        <td className="px-4 py-3 text-slate-700">
                          {item.customer_name ?? "Walk-in"}
                        </td>
                        <td className="px-4 py-3 text-xs">
                          {item.due_date ? (
                            <span
                              className={
                                item.is_overdue
                                  ? "font-semibold text-red-600"
                                  : "text-slate-600"
                              }
                            >
                              {item.due_date}
                              {item.is_overdue ? " (Overdue)" : ""}
                            </span>
                          ) : (
                            "—"
                          )}
                        </td>
                        <td className="px-4 py-3 text-right text-slate-600">
                          {formatINR(item.grand_total)}
                        </td>
                        <td className="px-4 py-3 text-right font-semibold text-slate-900">
                          {formatINR(item.balance_due)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {tab === "ledger" && report && (
        <div className="space-y-5">
          {/* P&L + GST + Trial Balance */}
          <div className="grid gap-4 lg:grid-cols-3">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center gap-2 text-xs font-semibold uppercase text-slate-400">
                <IndianRupee className="h-4 w-4 text-emerald-600" />
                Profit &amp; Loss
              </div>
              <dl className="mt-3 space-y-1.5 text-sm">
                <div className="flex justify-between">
                  <dt className="text-slate-600">Revenue</dt>
                  <dd className="font-semibold text-slate-900">
                    {formatINR(report.profit_and_loss.revenue)}
                  </dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-600">Total Expenses</dt>
                  <dd className="font-semibold text-slate-900">
                    {formatINR(report.profit_and_loss.total_expenses)}
                  </dd>
                </div>
                <div className="flex justify-between border-t border-slate-100 pt-1.5 font-bold">
                  <dt className="text-slate-900">Net Profit</dt>
                  <dd className="text-brand-700">
                    {formatINR(report.profit_and_loss.net_profit)}
                  </dd>
                </div>
              </dl>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="text-xs font-semibold uppercase text-slate-400">
                GST Output Summary
              </div>
              <dl className="mt-3 space-y-1.5 text-sm">
                <div className="flex justify-between">
                  <dt className="text-slate-600">CGST + SGST</dt>
                  <dd className="font-medium text-slate-900">
                    {formatINR(
                      Number(report.gst_summary.cgst_output) +
                        Number(report.gst_summary.sgst_output)
                    )}
                  </dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-600">IGST</dt>
                  <dd className="font-medium text-slate-900">
                    {formatINR(report.gst_summary.igst_output)}
                  </dd>
                </div>
                <div className="flex justify-between border-t border-slate-100 pt-1.5 font-bold">
                  <dt className="text-slate-900">Net GST Liability</dt>
                  <dd className="text-slate-900">
                    {formatINR(report.gst_summary.net_gst_liability)}
                  </dd>
                </div>
              </dl>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center gap-2 text-xs font-semibold uppercase text-slate-400">
                <Scale className="h-4 w-4 text-brand-600" />
                Trial Balance Integrity
              </div>
              <dl className="mt-3 space-y-1.5 text-sm">
                <div className="flex justify-between">
                  <dt className="text-slate-600">Total Debits</dt>
                  <dd className="font-medium">
                    {formatINR(report.trial_balance_check.total_debits)}
                  </dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-600">Total Credits</dt>
                  <dd className="font-medium">
                    {formatINR(report.trial_balance_check.total_credits)}
                  </dd>
                </div>
                <div className="border-t border-slate-100 pt-1.5 text-xs font-semibold">
                  {report.trial_balance_check.is_balanced ? (
                    <span className="text-emerald-700">
                      Balanced (Debits == Credits)
                    </span>
                  ) : (
                    <span className="text-red-600">Unbalanced</span>
                  )}
                </div>
              </dl>
            </div>
          </div>

          {/* Journal Entries */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="mb-3 text-sm font-bold text-slate-900">
              Posted Journal Entries ({journalEntries.length})
            </h3>
            {journalEntries.length === 0 ? (
              <p className="text-xs text-slate-500">No journal entries yet.</p>
            ) : (
              <div className="space-y-3">
                {journalEntries.map((je) => (
                  <div
                    key={je.id}
                    className="rounded-lg border border-slate-200 p-3 text-xs"
                  >
                    <div className="mb-2 flex items-center justify-between">
                      <span className="font-mono font-semibold text-slate-900">
                        {je.entry_number} · {je.entry_date}
                      </span>
                      <span className="text-slate-500">{je.memo}</span>
                    </div>
                    <div className="space-y-1">
                      {je.lines.map((ln) => (
                        <div
                          key={ln.id}
                          className="grid grid-cols-12 text-slate-700"
                        >
                          <span className="col-span-6">
                            {ln.account_code} · {ln.account_name}
                          </span>
                          <span className="col-span-3 text-right">
                            {Number(ln.debit_amount) > 0
                              ? `Dr ${formatINR(ln.debit_amount)}`
                              : ""}
                          </span>
                          <span className="col-span-3 text-right">
                            {Number(ln.credit_amount) > 0
                              ? `Cr ${formatINR(ln.credit_amount)}`
                              : ""}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      <CustomerKhataDrawer
        customerId={khataCustomerId}
        onClose={() => setKhataCustomerId(null)}
        onUpdated={() => {
          loadData();
        }}
      />
    </div>
  );
}
