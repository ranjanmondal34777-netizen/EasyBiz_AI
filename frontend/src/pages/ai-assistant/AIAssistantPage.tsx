import {
  Activity,
  Bot,
  CheckCircle2,
  Plus,
  Send,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Zap,
} from "lucide-react";
import { FormEvent, useCallback, useEffect, useRef, useState } from "react";

import {
  aiApi,
  approvalsApi,
  extractAssistantReplyText,
  extractErrorMessage,
} from "../../services/apiClient";
import { useAuthStore } from "../../stores/authStore";
import type {
  AgentApproval,
  AIChatCard,
  AIChatResponse,
  AIStatusResponse,
} from "../../types/api";
import { AgentTraceDrawer } from "./AgentTraceDrawer";

const STARTER_PROMPTS = [
  "Check low-stock items",
  "What should I discount or clear today?",
  "Show today's sales & profit",
  "Who has unpaid invoices?",
];

const WORKFLOW_ACTIONS: {
  id:
    | "low-stock-purchasing"
    | "daily-report"
    | "customer-retention"
    | "profit-decline";
  label: string;
}[] = [
  { id: "low-stock-purchasing", label: "Draft Low-Stock PO" },
  { id: "daily-report", label: "Run Daily Financial Brief" },
  { id: "customer-retention", label: "Draft Customer Retention Offer" },
  { id: "profit-decline", label: "Analyze Profit Trends" },
];

const AI_REQUEST_TIMEOUT_MS = 30000;

interface ChatTurn {
  id: string;
  role: "user" | "assistant";
  content: string;
  runId?: string;
  agentsUsed?: string[];
  cards?: AIChatCard[];
  approvals?: AgentApproval[];
  usedFallback?: boolean;
  totalTokens?: number;
  isErrorNotice?: boolean;
}

interface AIAssistantPageProps {
  compact?: boolean;
  initialPrompt?: string | null;
  onInitialPromptConsumed?: () => void;
  onApprovalChanged?: () => void;
  onOpenApprovals?: () => void;
}

function renderFormattedReply(text: string) {
  return text.split("\n").map((line, idx) => {
    const trimmed = line.trim();
    if (!trimmed) return <div key={idx} className="h-2" />;
    const parts = trimmed.split(/(\*\*[^*]+\*\*)/g);
    const rendered = parts.map((part, pIdx) => {
      if (part.startsWith("**") && part.endsWith("**")) {
        return (
          <strong key={pIdx} className="font-semibold text-slate-900">
            {part.slice(2, -2)}
          </strong>
        );
      }
      return <span key={pIdx}>{part}</span>;
    });

    if (trimmed.startsWith("- ") || trimmed.startsWith("* ")) {
      return (
        <li key={idx} className="ml-4 list-disc text-sm leading-relaxed">
          {rendered}
        </li>
      );
    }
    return (
      <p key={idx} className="text-sm leading-relaxed">
        {rendered}
      </p>
    );
  });
}

export function AIAssistantPage({
  compact = false,
  initialPrompt = null,
  onInitialPromptConsumed,
  onApprovalChanged,
  onOpenApprovals,
}: AIAssistantPageProps) {
  const { activeBusinessId, businesses } = useAuthStore();
  const activeBiz = businesses.find((b) => b.id === activeBusinessId);
  const canApprove =
    activeBiz?.role === "owner" || activeBiz?.role === "manager";

  const [status, setStatus] = useState<AIStatusResponse | null>(null);
  const [conversationId, setConversationId] = useState<string | undefined>(
    undefined
  );
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [traceRunId, setTraceRunId] = useState<string | null>(null);
  const [approvingId, setApprovingId] = useState<string | null>(null);
  const inFlightRef = useRef(false);

  const loadStatus = useCallback(async () => {
    if (!activeBusinessId) return;
    try {
      const s = await aiApi.getStatus();
      setStatus(s);
    } catch {
      // Ignore if status check fails
    }
  }, [activeBusinessId]);

  useEffect(() => {
    setTurns([]);
    setConversationId(undefined);
    loadStatus();
  }, [activeBusinessId, loadStatus]);

  const appendAssistantTurn = useCallback(
    (res: AIChatResponse) => {
      if (res.conversation_id) {
        setConversationId(res.conversation_id);
      }
      const extractedReply = extractAssistantReplyText(res);
      const replyText =
        extractedReply ||
        (res.approvals_created && res.approvals_created.length > 0
          ? `Queued ${res.approvals_created.length} pending proposal(s) (${res.approvals_created
              .map((a) => a.title)
              .join(", ")}) for review in Approvals.`
          : res.cards && res.cards.length > 0
          ? `Completed ${res.cards.map((c) => c.title).join(", ")}.`
          : "Analysis completed.");

      setTurns((prev) => [
        ...prev,
        {
          id: res.run_id || `a-${Date.now()}`,
          role: "assistant",
          content: replyText,
          runId: res.run_id,
          agentsUsed: res.agents_used,
          cards: res.cards,
          approvals: res.approvals_created,
          usedFallback: res.used_fallback,
          totalTokens: res.total_tokens,
        },
      ]);
      if (res.approvals_created && res.approvals_created.length > 0) {
        onApprovalChanged?.();
      }
    },
    [onApprovalChanged]
  );

  const executeAiTurn = useCallback(
    async (
      userContent: string,
      requestFn: (signal: AbortSignal) => Promise<AIChatResponse>
    ) => {
      if (inFlightRef.current) return;
      inFlightRef.current = true;
      setError(null);
      setSending(true);
      setTurns((prev) => [
        ...prev,
        { id: `u-${Date.now()}`, role: "user", content: userContent },
      ]);

      const controller = new AbortController();
      let didTimeOut = false;
      let timeoutId: number | undefined;
      const timeoutPromise = new Promise<never>((_, reject) => {
        timeoutId = window.setTimeout(() => {
          didTimeOut = true;
          controller.abort();
          reject(new Error("Request timeout after 30 seconds"));
        }, AI_REQUEST_TIMEOUT_MS);
      });

      try {
        const res = await Promise.race([
          requestFn(controller.signal),
          timeoutPromise,
        ]);
        appendAssistantTurn(res);
      } catch (err) {
        const isTimeout =
          didTimeOut ||
          controller.signal.aborted ||
          (err instanceof Error &&
            (err.name === "CanceledError" ||
              err.name === "AbortError" ||
              err.message.toLowerCase().includes("timeout")));
        const friendlyMsg = isTimeout
          ? "The Executive Agent took longer than 30 seconds to respond. If a Purchase Order or action was drafted, you can review it in Approvals—or please retry your question."
          : `${extractErrorMessage(err)}. Please retry or check Approvals.`;
        setError(friendlyMsg);
        setTurns((prev) => [
          ...prev,
          {
            id: `err-${Date.now()}`,
            role: "assistant",
            content: friendlyMsg,
            usedFallback: true,
            isErrorNotice: true,
          },
        ]);
        onApprovalChanged?.();
      } finally {
        if (timeoutId !== undefined) {
          window.clearTimeout(timeoutId);
        }
        inFlightRef.current = false;
        setSending(false);
      }
    },
    [appendAssistantTurn, onApprovalChanged]
  );

  const sendMessage = useCallback(
    async (text: string) => {
      const trimmed = text.trim();
      if (!trimmed) return;
      setInput("");
      await executeAiTurn(trimmed, (signal) =>
        aiApi.chat(
          {
            message: trimmed,
            conversation_id: conversationId,
          },
          { signal, timeoutMs: AI_REQUEST_TIMEOUT_MS }
        )
      );
    },
    [conversationId, executeAiTurn]
  );

  useEffect(() => {
    if (initialPrompt && initialPrompt.trim() && !inFlightRef.current) {
      const promptToRun = initialPrompt;
      onInitialPromptConsumed?.();
      sendMessage(promptToRun);
    }
  }, [initialPrompt, onInitialPromptConsumed, sendMessage]);

  const triggerWorkflow = async (
    wfId: (typeof WORKFLOW_ACTIONS)[number]["id"],
    label: string
  ) => {
    await executeAiTurn(`Run workflow: ${label}`, (signal) =>
      aiApi.runWorkflow(wfId, undefined, {
        signal,
        timeoutMs: AI_REQUEST_TIMEOUT_MS,
      })
    );
  };

  const handleInlineApprove = async (turnId: string, approval: AgentApproval) => {
    setApprovingId(approval.id);
    setError(null);
    try {
      const updated = await approvalsApi.approve(approval.id);
      setTurns((prev) =>
        prev.map((t) =>
          t.id !== turnId
            ? t
            : {
                ...t,
                approvals: t.approvals?.map((a) =>
                  a.id === updated.id ? updated : a
                ),
              }
        )
      );
      onApprovalChanged?.();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setApprovingId(null);
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    await sendMessage(input);
  };

  const handleNewChat = () => {
    setTurns([]);
    setConversationId(undefined);
    setError(null);
  };

  return (
    <div
      className={`flex flex-col ${
        compact
          ? "h-full"
          : "h-[calc(100dvh-11.5rem)] min-h-[400px] lg:h-[calc(100dvh-8.5rem)]"
      }`}
    >
      {/* Header */}
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2
            className={`font-bold text-slate-900 ${
              compact ? "text-base" : "text-xl sm:text-2xl"
            }`}
          >
            AI Business Assistant
          </h2>
          <p className="text-xs text-slate-500">
            Multi-agent insights &amp; human-approved workflows
          </p>
        </div>

        <div className="flex items-center gap-2">
          {status && (
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ${
                status.configured
                  ? "bg-emerald-50 text-emerald-700"
                  : "bg-amber-50 text-amber-700"
              }`}
            >
              <Sparkles className="h-3.5 w-3.5" />
              {status.configured
                ? `${status.provider.toUpperCase()} (${status.model_name})`
                : "Offline-Safe Mode"}
            </span>
          )}
          {turns.length > 0 && (
            <button
              type="button"
              onClick={handleNewChat}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <Plus className="h-3.5 w-3.5" />
              New Chat
            </button>
          )}
        </div>
      </div>

      {/* Quick Workflow Triggers */}
      <div className="mb-3 flex flex-wrap gap-1.5">
        {WORKFLOW_ACTIONS.map((wf) => (
          <button
            key={wf.id}
            type="button"
            disabled={sending}
            onClick={() => triggerWorkflow(wf.id, wf.label)}
            className="inline-flex items-center gap-1 rounded-lg border border-brand-200 bg-brand-50/70 px-2.5 py-1.5 text-xs font-semibold text-brand-700 transition hover:bg-brand-100 disabled:opacity-50"
          >
            <Zap className="h-3.5 w-3.5" />
            {wf.label}
          </button>
        ))}
      </div>

      {error && (
        <div className="mb-3 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2 text-xs text-red-700">
          {error}
        </div>
      )}

      {/* Conversation Area */}
      <div className="flex-1 space-y-4 overflow-y-auto rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        {turns.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center py-8 text-center">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-brand-50 text-brand-600">
              <Bot className="h-6 w-6" />
            </div>
            <h3 className="mt-3 text-base font-bold text-slate-900">
              Ask anything or trigger a workflow
            </h3>
            <p className="mt-1 max-w-md text-xs text-slate-500">
              All consequential actions (Purchase Orders, marketing offers) are
              created as pending proposals for your approval.
            </p>
            <div className="mt-5 flex flex-wrap justify-center gap-2">
              {STARTER_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => sendMessage(prompt)}
                  className="rounded-full border border-slate-200 bg-slate-50 px-3.5 py-1.5 text-xs font-medium text-slate-700 transition hover:border-brand-500 hover:bg-brand-50 hover:text-brand-700"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        ) : (
          turns.map((turn) => (
            <div
              key={turn.id}
              className={`flex ${
                turn.role === "user" ? "justify-end" : "justify-start"
              }`}
            >
              {turn.role === "user" ? (
                <div className="max-w-[85%] rounded-2xl rounded-br-sm bg-brand-600 px-4 py-2.5 text-sm text-white">
                  {turn.content}
                </div>
              ) : (
                <div className="w-full max-w-2xl space-y-3 rounded-2xl rounded-bl-sm border border-slate-200 bg-slate-50/70 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="inline-flex items-center gap-1 rounded bg-brand-50 px-2 py-0.5 text-[11px] font-semibold text-brand-700">
                        <Bot className="h-3 w-3" />
                        Executive Agent
                      </span>
                      {turn.agentsUsed?.map((slug) => (
                        <span
                          key={slug}
                          className="rounded bg-white px-2 py-0.5 text-[11px] font-medium text-slate-600 ring-1 ring-slate-200"
                        >
                          {slug}
                        </span>
                      ))}
                      {turn.usedFallback && (
                        <span className="inline-flex items-center gap-1 rounded bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-700">
                          <ShieldAlert className="h-3 w-3" />
                          Offline-Safe
                        </span>
                      )}
                    </div>

                    {turn.runId && (
                      <button
                        type="button"
                        onClick={() => setTraceRunId(turn.runId!)}
                        className="inline-flex items-center gap-1 text-xs font-medium text-brand-600 hover:underline"
                      >
                        <Activity className="h-3.5 w-3.5" />
                        View Agent Trace
                      </button>
                    )}
                  </div>

                  <div className="space-y-1 text-slate-800">
                    {renderFormattedReply(turn.content)}
                  </div>

                  {onOpenApprovals &&
                    (turn.approvals?.length ||
                      /pending approval|awaiting.*approval|approvals/i.test(
                        turn.content
                      )) && (
                      <div className="pt-1">
                        <button
                          type="button"
                          onClick={onOpenApprovals}
                          className="inline-flex items-center gap-1.5 rounded-lg bg-[#24123A] px-3 py-1.5 text-xs font-bold text-[#FFD76A] transition hover:bg-[#3A2159]"
                        >
                          <ShieldCheck className="h-3.5 w-3.5" />
                          Open Approvals Queue →
                        </button>
                      </div>
                    )}

                  {/* Inline Approval Cards */}
                  {turn.approvals && turn.approvals.length > 0 && (
                    <div className="space-y-2 pt-1">
                      {turn.approvals.map((appr) => (
                        <div
                          key={appr.id}
                          className="rounded-xl border border-amber-200 bg-amber-50/60 p-3 text-xs"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="inline-flex items-center gap-1 font-bold text-slate-900">
                              <ShieldCheck className="h-4 w-4 text-amber-700" />
                              {appr.title}
                            </span>
                            <span className="rounded-full bg-white px-2 py-0.5 text-[10px] font-semibold uppercase text-amber-800 ring-1 ring-amber-200">
                              {appr.status}
                            </span>
                          </div>
                          <p className="mt-1 text-slate-600">{appr.summary}</p>
                          <div className="mt-2.5 flex flex-wrap items-center gap-2">
                            {appr.status === "pending" && canApprove && (
                              <button
                                type="button"
                                disabled={approvingId === appr.id}
                                onClick={() =>
                                  handleInlineApprove(turn.id, appr)
                                }
                                className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                              >
                                <CheckCircle2 className="h-3.5 w-3.5" />
                                {approvingId === appr.id
                                  ? "Executing..."
                                  : "Approve & Execute"}
                              </button>
                            )}
                            {onOpenApprovals && (
                              <button
                                type="button"
                                onClick={onOpenApprovals}
                                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                              >
                                Review in Approvals Center →
                              </button>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}

                  {/* Structured Metric Cards */}
                  {turn.cards && turn.cards.length > 0 && (
                    <div className="grid gap-3 pt-1 sm:grid-cols-2">
                      {turn.cards.map((card, cIdx) => (
                        <div
                          key={cIdx}
                          className="rounded-xl border border-slate-200 bg-white p-3"
                        >
                          <p className="text-xs font-bold text-slate-900">
                            {card.title}
                          </p>
                          <div className="mt-2 grid grid-cols-2 gap-2">
                            {card.metrics.map((m, mIdx) => (
                              <div key={mIdx} className="rounded bg-slate-50 p-2">
                                <p className="text-[10px] uppercase text-slate-400">
                                  {m.label}
                                </p>
                                <p className="text-xs font-bold text-slate-900">
                                  {m.value}
                                </p>
                              </div>
                            ))}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          ))
        )}

        {sending && (
          <div className="max-w-md space-y-2 rounded-2xl border border-slate-200 bg-slate-50 p-4">
            <div className="flex items-center gap-2 text-xs font-semibold text-brand-700">
              <Bot className="h-4 w-4 animate-bounce" />
              Executive Agent is coordinating specialized agents...
            </div>
            <div className="h-3 w-3/4 animate-pulse rounded bg-slate-200" />
            <div className="h-3 w-1/2 animate-pulse rounded bg-slate-200" />
          </div>
        )}
      </div>

      {/* Input Form */}
      <form onSubmit={handleSubmit} className="mt-3 flex items-center gap-2">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={sending}
          placeholder="Ask about low stock, reorder POs, profit decline, or customer retention..."
          className="min-w-0 flex-1 rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm shadow-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20 disabled:opacity-60 sm:px-4"
        />
        <button
          type="submit"
          disabled={sending || !input.trim()}
          className="inline-flex shrink-0 items-center gap-1.5 rounded-xl bg-brand-600 px-3.5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-700 disabled:opacity-50 sm:px-4"
        >
          <Send className="h-4 w-4" />
          Send
        </button>
      </form>

      <AgentTraceDrawer
        runId={traceRunId}
        onClose={() => setTraceRunId(null)}
      />
    </div>
  );
}
