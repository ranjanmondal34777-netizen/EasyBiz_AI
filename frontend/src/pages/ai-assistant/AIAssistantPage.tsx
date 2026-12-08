import {
  Activity,
  Bot,
  Plus,
  Send,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { FormEvent, useCallback, useEffect, useState } from "react";

import { aiApi, extractErrorMessage } from "../../services/apiClient";
import { useAuthStore } from "../../stores/authStore";
import type { AIChatCard, AIStatusResponse } from "../../types/api";
import { AgentTraceDrawer } from "./AgentTraceDrawer";

const STARTER_PROMPTS = [
  "Check low-stock items",
  "Show today's sales & profit",
  "Who has unpaid invoices?",
  "Summarize GST collected this month",
];

interface ChatTurn {
  id: string;
  role: "user" | "assistant";
  content: string;
  runId?: string;
  agentsUsed?: string[];
  cards?: AIChatCard[];
  usedFallback?: boolean;
  totalTokens?: number;
}

interface AIAssistantPageProps {
  compact?: boolean;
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

export function AIAssistantPage({ compact = false }: AIAssistantPageProps) {
  const activeBusinessId = useAuthStore((s) => s.activeBusinessId);

  const [status, setStatus] = useState<AIStatusResponse | null>(null);
  const [conversationId, setConversationId] = useState<string | undefined>(
    undefined
  );
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [traceRunId, setTraceRunId] = useState<string | null>(null);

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

  const sendMessage = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || sending) return;

    setError(null);
    setSending(true);
    const tempUserId = `u-${Date.now()}`;
    setTurns((prev) => [
      ...prev,
      { id: tempUserId, role: "user", content: trimmed },
    ]);
    setInput("");

    try {
      const res = await aiApi.chat({
        message: trimmed,
        conversation_id: conversationId,
      });
      setConversationId(res.conversation_id);
      setTurns((prev) => [
        ...prev,
        {
          id: res.run_id,
          role: "assistant",
          content: res.reply,
          runId: res.run_id,
          agentsUsed: res.agents_used,
          cards: res.cards,
          usedFallback: res.used_fallback,
          totalTokens: res.total_tokens,
        },
      ]);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSending(false);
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
        compact ? "h-full" : "h-[calc(100vh-8rem)] min-h-[540px]"
      }`}
    >
      {/* Header */}
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2
            className={`font-bold text-slate-900 ${
              compact ? "text-base" : "text-xl sm:text-2xl"
            }`}
          >
            AI Business Assistant
          </h2>
          <p className="text-xs text-slate-500">
            Read-only Executive, Inventory, Finance &amp; Sales multi-agent insights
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
              Ask anything about your business
            </h3>
            <p className="mt-1 max-w-md text-xs text-slate-500">
              Answers are grounded in your verified PostgreSQL inventory, sales,
              invoices, and double-entry ledger data.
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
              Executive Agent is routing &amp; querying verified tools...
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
          placeholder="Ask about low stock, today's sales, P&L, GST, or unpaid invoices..."
          className="flex-1 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm shadow-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20 disabled:opacity-60"
        />
        <button
          type="submit"
          disabled={sending || !input.trim()}
          className="inline-flex items-center gap-1.5 rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-700 disabled:opacity-50"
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
