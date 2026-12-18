import { Activity, Clock, Cpu, Wrench, X } from "lucide-react";
import { useEffect, useState } from "react";

import { ModalPortal } from "../../components/common/ModalPortal";
import { aiApi, extractErrorMessage } from "../../services/apiClient";
import type { AgentRunDetail } from "../../types/api";

interface AgentTraceDrawerProps {
  runId: string | null;
  onClose: () => void;
}

export function AgentTraceDrawer({ runId, onClose }: AgentTraceDrawerProps) {
  const [trace, setTrace] = useState<AgentRunDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!runId) {
      setTrace(null);
      return;
    }
    let cancelled = false;
    async function loadTrace() {
      setLoading(true);
      setError(null);
      try {
        const detail = await aiApi.getRunDetail(runId!);
        if (!cancelled) setTrace(detail);
      } catch (err) {
        if (!cancelled) setError(extractErrorMessage(err));
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    loadTrace();
    return () => {
      cancelled = true;
    };
  }, [runId]);

  if (!runId) return null;

  const totalTokens =
    trace?.usage.reduce((acc, u) => acc + u.total_tokens, 0) ?? 0;

  return (
    <ModalPortal>
      <div className="fixed inset-0 z-[100] !m-0 flex justify-end bg-slate-900/50 backdrop-blur-[2px]">
        <div className="relative z-[101] flex h-full w-full max-w-lg flex-col bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div className="flex items-center gap-2">
            <Activity className="h-5 w-5 text-brand-600" />
            <div>
              <h3 className="text-base font-bold text-slate-900">
                Agent Execution Trace
              </h3>
              <p className="font-mono text-[11px] text-slate-400">{runId}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md p-1 text-slate-400 hover:bg-slate-100"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-5 overflow-y-auto p-5">
          {loading ? (
            <div className="space-y-3">
              {[1, 2, 3].map((i) => (
                <div
                  key={i}
                  className="h-20 animate-pulse rounded-xl bg-slate-100"
                />
              ))}
            </div>
          ) : error ? (
            <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
              {error}
            </div>
          ) : trace ? (
            <>
              {/* Pipeline Summary */}
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Orchestration Flow
                </p>
                <div className="mt-2 flex flex-wrap items-center gap-1.5 text-xs">
                  <span className="rounded-md bg-brand-600 px-2 py-1 font-semibold text-white">
                    executive_agent
                  </span>
                  {trace.selected_agents.map((slug) => (
                    <span key={slug} className="flex items-center gap-1.5">
                      <span className="text-slate-400">→</span>
                      <span className="rounded-md border border-brand-200 bg-white px-2 py-1 font-semibold text-brand-700">
                        {slug}
                      </span>
                    </span>
                  ))}
                </div>
                {trace.error_message && (
                  <p className="mt-2 text-xs text-amber-700">
                    Fallback reason: {trace.error_message}
                  </p>
                )}
              </div>

              {/* Tool Calls */}
              <div>
                <h4 className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
                  <Wrench className="h-3.5 w-3.5" />
                  Tool Calls ({trace.tool_calls.length})
                </h4>
                <div className="space-y-2.5">
                  {trace.tool_calls.map((tc) => (
                    <div
                      key={tc.id}
                      className="rounded-lg border border-slate-200 p-3 text-xs"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-mono font-semibold text-slate-900">
                          {tc.tool_name}
                        </span>
                        <div className="flex items-center gap-2">
                          <span className="inline-flex items-center gap-1 text-slate-500">
                            <Clock className="h-3 w-3" />
                            {tc.duration_ms} ms
                          </span>
                          <span
                            className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
                              tc.status === "success"
                                ? "bg-emerald-50 text-emerald-700"
                                : "bg-red-50 text-red-700"
                            }`}
                          >
                            {tc.status}
                          </span>
                        </div>
                      </div>
                      <pre className="mt-2 max-h-36 overflow-auto rounded bg-slate-900 p-2 text-[11px] text-slate-100">
                        {JSON.stringify(tc.output_summary, null, 2)}
                      </pre>
                    </div>
                  ))}
                </div>
              </div>

              {/* Token Usage */}
              <div>
                <h4 className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
                  <Cpu className="h-3.5 w-3.5" />
                  Model &amp; Token Usage ({totalTokens} total tokens)
                </h4>
                {trace.usage.length === 0 ? (
                  <p className="text-xs text-slate-500">
                    0 tokens (executed in offline-safe deterministic mode).
                  </p>
                ) : (
                  <div className="space-y-2">
                    {trace.usage.map((u) => (
                      <div
                        key={u.id}
                        className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-xs"
                      >
                        <div>
                          <p className="font-semibold uppercase text-slate-900">
                            {u.provider} · {u.model_name}
                          </p>
                          <p className="text-slate-500">
                            Prompt: {u.prompt_tokens} · Completion:{" "}
                            {u.completion_tokens}
                          </p>
                        </div>
                        <span className="font-mono font-semibold text-brand-700">
                          {u.total_tokens} tok
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </>
          ) : null}
        </div>
      </div>
    </div>
    </ModalPortal>
  );
}
