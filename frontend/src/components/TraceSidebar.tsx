import {
  ShieldCheck,
  ShieldAlert,
  BookOpen,
  Database,
  Clock,
  Cpu,
  Mic,
  MessageSquare,
  Ticket as TicketIcon,
  RefreshCw,
  EyeOff,
  CheckCircle2,
  XCircle,
} from 'lucide-react';
import type { AgentResponse, Ticket } from '../types';

interface TraceSidebarProps {
  activeTab: 'trace' | 'tickets';
  onTabChange: (tab: 'trace' | 'tickets') => void;
  selectedTrace: AgentResponse | null;
  tickets: Ticket[];
  loadingTickets: boolean;
  onRefreshTickets: () => void;
}

const PRIORITY_STYLES: Record<Ticket['priority'], string> = {
  urgent: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
  high: 'bg-orange-500/15 text-orange-300 border-orange-500/30',
  medium: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  low: 'bg-slate-500/15 text-slate-300 border-slate-500/30',
};

export default function TraceSidebar({
  activeTab,
  onTabChange,
  selectedTrace,
  tickets,
  loadingTickets,
  onRefreshTickets,
}: TraceSidebarProps) {
  return (
    <aside className="flex h-full w-full flex-col border-l border-slate-800/80 bg-slate-900/50 backdrop-blur lg:w-[370px] xl:w-[400px]">
      {/* Tab Header */}
      <div className="flex items-center justify-between border-b border-slate-800/80 px-4 py-3">
        <div className="flex rounded-lg bg-slate-950/80 p-1 ring-1 ring-slate-800">
          <button
            type="button"
            onClick={() => onTabChange('trace')}
            className={`flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition ${
              activeTab === 'trace'
                ? 'bg-indigo-600 text-white shadow'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <ShieldCheck className="h-3.5 w-3.5" />
            Agent Trace
          </button>
          <button
            type="button"
            onClick={() => onTabChange('tickets')}
            className={`flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition ${
              activeTab === 'tickets'
                ? 'bg-indigo-600 text-white shadow'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <TicketIcon className="h-3.5 w-3.5" />
            Tickets ({tickets.length})
          </button>
        </div>

        {activeTab === 'tickets' && (
          <button
            type="button"
            onClick={onRefreshTickets}
            disabled={loadingTickets}
            className="rounded-lg border border-slate-800 p-1.5 text-slate-400 transition hover:bg-slate-800 hover:text-slate-200"
            title="Refresh tickets from Postgres"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loadingTickets ? 'animate-spin' : ''}`} />
          </button>
        )}
      </div>

      {/* Body */}
      <div className="flex-1 space-y-4 overflow-y-auto p-4 text-xs">
        {activeTab === 'trace' ? (
          !selectedTrace ? (
            <div className="flex h-full flex-col items-center justify-center rounded-2xl border border-dashed border-slate-800 p-6 text-center text-slate-500">
              <ShieldCheck className="mb-3 h-8 w-8 text-slate-700" />
              <p className="font-medium text-slate-300">Live Agent Inspector</p>
              <p className="mt-1 leading-relaxed">
                Send a text or voice message to inspect guardrail decisions, PII redactions,
                pgvector RAG sources, and MCP PostgreSQL tool calls.
              </p>
            </div>
          ) : (
            <>
              {/* Summary Metrics */}
              <div className="grid grid-cols-3 gap-2">
                <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-2.5">
                  <div className="flex items-center gap-1 text-[10px] uppercase tracking-wider text-slate-500">
                    {selectedTrace.channel === 'voice' ? (
                      <Mic className="h-3 w-3 text-indigo-400" />
                    ) : (
                      <MessageSquare className="h-3 w-3 text-sky-400" />
                    )}
                    Channel
                  </div>
                  <div className="mt-1 font-semibold capitalize text-slate-200">
                    {selectedTrace.channel}
                  </div>
                </div>
                <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-2.5">
                  <div className="flex items-center gap-1 text-[10px] uppercase tracking-wider text-slate-500">
                    <Clock className="h-3 w-3 text-emerald-400" />
                    Latency
                  </div>
                  <div className="mt-1 font-semibold tabular-nums text-slate-200">
                    {Math.round(selectedTrace.latency_ms)} ms
                  </div>
                </div>
                <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-2.5">
                  <div className="flex items-center gap-1 text-[10px] uppercase tracking-wider text-slate-500">
                    <Cpu className="h-3 w-3 text-amber-400" />
                    LLM Calls
                  </div>
                  <div className="mt-1 font-semibold tabular-nums text-slate-200">
                    {selectedTrace.llm_calls}
                  </div>
                </div>
              </div>

              {/* Guardrails Section */}
              <section className="rounded-2xl border border-slate-800 bg-slate-950/60 p-3.5">
                <div className="mb-2.5 flex items-center justify-between">
                  <h3 className="flex items-center gap-1.5 font-semibold text-slate-200">
                    {selectedTrace.guardrails.injection_blocked ? (
                      <ShieldAlert className="h-4 w-4 text-rose-400" />
                    ) : (
                      <ShieldCheck className="h-4 w-4 text-emerald-400" />
                    )}
                    Guardrails
                  </h3>
                  <span className="rounded-full bg-slate-800 px-2 py-0.5 text-[10px] uppercase tracking-wide text-slate-300">
                    {selectedTrace.status.replace('_', ' ')}
                  </span>
                </div>

                <div className="space-y-1.5">
                  <GuardrailRow
                    label="Prompt Injection Check"
                    passed={!selectedTrace.guardrails.injection_blocked}
                    passText="Clean"
                    failText="Blocked"
                  />
                  <GuardrailRow
                    label="HR/IT Scope Check"
                    passed={!selectedTrace.guardrails.offtopic_blocked}
                    passText="In Scope"
                    failText="Refused"
                  />
                  <div className="flex items-center justify-between rounded-lg bg-slate-900/80 px-2.5 py-1.5">
                    <span className="flex items-center gap-1.5 text-slate-400">
                      <EyeOff className="h-3.5 w-3.5" />
                      PII Redactions
                    </span>
                    <span className="font-medium text-amber-300">
                      in: {selectedTrace.guardrails.input_pii_redactions.length} · out:{' '}
                      {selectedTrace.guardrails.output_pii_redactions.length}
                    </span>
                  </div>
                </div>

                {(selectedTrace.guardrails.input_pii_redactions.length > 0 ||
                  selectedTrace.guardrails.output_pii_redactions.length > 0) && (
                  <div className="mt-2.5 flex flex-wrap gap-1.5">
                    {[
                      ...selectedTrace.guardrails.input_pii_redactions.map((r) => ({
                        ...r,
                        where: 'IN',
                      })),
                      ...selectedTrace.guardrails.output_pii_redactions.map((r) => ({
                        ...r,
                        where: 'OUT',
                      })),
                    ].map((r, i) => (
                      <span
                        key={i}
                        className="rounded-md border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[10px] font-medium text-amber-300"
                      >
                        {r.where}: {r.type} → {r.replacement}
                      </span>
                    ))}
                  </div>
                )}

                {selectedTrace.guardrails.notes.length > 0 && (
                  <ul className="mt-2.5 space-y-1 border-t border-slate-800/70 pt-2 text-[11px] text-slate-400">
                    {selectedTrace.guardrails.notes.map((n, i) => (
                      <li key={i} className="leading-snug">
                        • {n}
                      </li>
                    ))}
                  </ul>
                )}
              </section>

              {/* RAG Sources */}
              <section className="rounded-2xl border border-slate-800 bg-slate-950/60 p-3.5">
                <h3 className="mb-2.5 flex items-center gap-1.5 font-semibold text-slate-200">
                  <BookOpen className="h-4 w-4 text-sky-400" />
                  RAG Policy Sources ({selectedTrace.sources.length})
                </h3>
                {selectedTrace.sources.length === 0 ? (
                  <p className="text-slate-500">No policy chunks used for this turn.</p>
                ) : (
                  <div className="space-y-2.5">
                    {selectedTrace.sources.map((src, i) => (
                      <div
                        key={`${src.source_file}-${i}`}
                        className="rounded-xl border border-slate-800 bg-slate-900/70 p-2.5"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div>
                            <div className="font-semibold text-sky-300">{src.source_file}</div>
                            <div className="text-[11px] text-slate-400">{src.section}</div>
                          </div>
                          <span className="shrink-0 rounded-full bg-sky-500/15 px-2 py-0.5 text-[10px] font-semibold tabular-nums text-sky-300">
                            {(src.similarity * 100).toFixed(0)}%
                          </span>
                        </div>
                        <div className="mt-1.5 h-1 w-full overflow-hidden rounded-full bg-slate-800">
                          <div
                            className="h-full rounded-full bg-sky-500"
                            style={{ width: `${Math.min(100, Math.round(src.similarity * 100))}%` }}
                          />
                        </div>
                        <p className="mt-2 line-clamp-3 text-[11px] leading-relaxed text-slate-400">
                          {src.excerpt}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              {/* MCP Tool Calls */}
              <section className="rounded-2xl border border-slate-800 bg-slate-950/60 p-3.5">
                <h3 className="mb-2.5 flex items-center gap-1.5 font-semibold text-slate-200">
                  <Database className="h-4 w-4 text-emerald-400" />
                  MCP Postgres Calls ({selectedTrace.mcp_calls.length})
                </h3>
                {selectedTrace.mcp_calls.length === 0 ? (
                  <p className="text-slate-500">No MCP database tools invoked for this turn.</p>
                ) : (
                  <div className="space-y-2.5">
                    {selectedTrace.mcp_calls.map((call, i) => (
                      <div
                        key={`${call.tool}-${i}`}
                        className="rounded-xl border border-slate-800 bg-slate-900/70 p-2.5"
                      >
                        <div className="flex items-center justify-between">
                          <code className="font-semibold text-emerald-300">{call.tool}</code>
                          <span className="tabular-nums text-[10px] text-slate-500">
                            {Math.round(call.latency_ms)} ms
                          </span>
                        </div>
                        <pre className="mt-1.5 overflow-x-auto rounded-lg bg-slate-950 p-2 text-[10px] text-slate-300">
                          {JSON.stringify(call.arguments, null, 2)}
                        </pre>
                        <pre className="mt-1.5 max-h-40 overflow-auto rounded-lg bg-slate-950 p-2 text-[10px] text-emerald-200/90">
                          {JSON.stringify(call.result, null, 2)}
                        </pre>
                      </div>
                    ))}
                  </div>
                )}
              </section>
            </>
          )
        ) : (
          <div className="space-y-2.5">
            {tickets.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-slate-800 p-6 text-center text-slate-500">
                No tickets found in Postgres yet.
              </div>
            ) : (
              tickets.map((t) => (
                <div
                  key={t.ticket_id}
                  className="rounded-2xl border border-slate-800 bg-slate-950/70 p-3.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono font-semibold text-indigo-300">{t.ticket_id}</span>
                    <div className="flex items-center gap-1.5">
                      <span
                        className={`rounded-full border px-2 py-0.5 text-[10px] font-medium uppercase ${PRIORITY_STYLES[t.priority]}`}
                      >
                        {t.priority}
                      </span>
                      <span className="rounded-full bg-slate-800 px-2 py-0.5 text-[10px] text-slate-300">
                        {t.category}
                      </span>
                    </div>
                  </div>
                  <p className="mt-2 font-medium text-slate-200">{t.title}</p>
                  <p className="mt-1 text-[11px] leading-relaxed text-slate-400">{t.description}</p>
                  <div className="mt-2.5 flex items-center justify-between border-t border-slate-800/70 pt-2 text-[10px] text-slate-500">
                    <span>Employee: {t.employee_id || 'N/A'}</span>
                    <span className="text-emerald-400">{t.status}</span>
                  </div>
                </div>
              ))
            )}
          </div>
        )}
      </div>
    </aside>
  );
}

function GuardrailRow({
  label,
  passed,
  passText,
  failText,
}: {
  label: string;
  passed: boolean;
  passText: string;
  failText: string;
}) {
  return (
    <div className="flex items-center justify-between rounded-lg bg-slate-900/80 px-2.5 py-1.5">
      <span className="text-slate-400">{label}</span>
      <span
        className={`flex items-center gap-1 font-medium ${passed ? 'text-emerald-400' : 'text-rose-400'}`}
      >
        {passed ? <CheckCircle2 className="h-3.5 w-3.5" /> : <XCircle className="h-3.5 w-3.5" />}
        {passed ? passText : failText}
      </span>
    </div>
  );
}
