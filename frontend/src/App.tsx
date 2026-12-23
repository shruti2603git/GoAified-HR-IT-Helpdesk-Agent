import { useEffect, useRef, useState } from 'react';
import {
  Bot,
  Send,
  Volume2,
  Square,
  Mic,
  ShieldAlert,
  Ban,
  HelpCircle,
  EyeOff,
  BookOpen,
  Database,
  Loader2,
  Sparkles,
  User,
  PanelRightOpen,
  PanelRightClose,
} from 'lucide-react';
import { fetchHealth, fetchTickets, sendChatMessage, sendVoiceMessage, synthesizeTts } from './api';
import type { AgentResponse, ChatMessage, HealthResponse, Ticket } from './types';
import VoiceButton from './components/VoiceButton';
import TraceSidebar from './components/TraceSidebar';

const WELCOME_MESSAGE: ChatMessage = {
  id: 'welcome',
  role: 'assistant',
  channel: 'text',
  timestamp: new Date(),
  content:
    "Hi! I'm GoAified's HR & IT Helpdesk Agent. Ask by typing or speaking — both channels pass through the exact same LangGraph guardrails (prompt-injection blocking, PII redaction, and HR/IT scope enforcement).\n\nTry asking about leave/remote/VPN policies, any employee (by ID like `E101`–`E115` or by name), listing a department, or creating a support ticket!",
};

function base64ToAudioUrl(b64: string, mime = 'audio/mpeg'): string {
  const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
  const blob = new Blob([bytes], { type: mime });
  return URL.createObjectURL(blob);
}

export default function App() {
  const [messages, setMessages] = useState<ChatMessage[]>([WELCOME_MESSAGE]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [loadingTickets, setLoadingTickets] = useState(false);
  const [selectedTrace, setSelectedTrace] = useState<AgentResponse | null>(null);
  const [sidebarTab, setSidebarTab] = useState<'trace' | 'tickets'>('trace');
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [speakingId, setSpeakingId] = useState<string | null>(null);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audioUrlRef = useRef<string | null>(null);
  const ttsAbortRef = useRef<AbortController | null>(null);

  const loadTickets = async () => {
    setLoadingTickets(true);
    try {
      const list = await fetchTickets();
      setTickets(list);
    } catch {
      // Backend may be starting
    } finally {
      setLoadingTickets(false);
    }
  };

  useEffect(() => {
    fetchHealth()
      .then(setHealth)
      .catch(() => setHealth(null));
    void loadTickets();
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  const stopSpeaking = () => {
    ttsAbortRef.current?.abort();
    ttsAbortRef.current = null;
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      audioRef.current = null;
    }
    if (audioUrlRef.current) {
      URL.revokeObjectURL(audioUrlRef.current);
      audioUrlRef.current = null;
    }
    setSpeakingId(null);
  };

  const playAudioUrl = (url: string, msgId: string) => {
    stopSpeaking();
    audioUrlRef.current = url;
    const audio = new Audio(url);
    audioRef.current = audio;
    setSpeakingId(msgId);
    audio.onended = () => stopSpeaking();
    audio.onerror = () => stopSpeaking();
    audio.play().catch(() => stopSpeaking());
  };

  const handleSpeakText = async (msg: ChatMessage) => {
    if (speakingId === msg.id) {
      stopSpeaking();
      return;
    }
    if (msg.meta?.audio_base64) {
      playAudioUrl(base64ToAudioUrl(msg.meta.audio_base64, msg.meta.audio_mime), msg.id);
      return;
    }
    stopSpeaking();
    const controller = new AbortController();
    ttsAbortRef.current = controller;
    setSpeakingId(msg.id);
    try {
      const blob = await synthesizeTts(msg.content, controller.signal);
      if (controller.signal.aborted) return;
      const url = URL.createObjectURL(blob);
      playAudioUrl(url, msg.id);
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') return;
      stopSpeaking();
      setErrorBanner(err instanceof Error ? err.message : 'TTS playback failed.');
    }
  };

  const handleSendText = async (textOverride?: string) => {
    const query = (textOverride ?? input).trim();
    if (!query || loading) return;

    setErrorBanner(null);
    setInput('');
    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: 'user',
      content: query,
      channel: 'text',
      timestamp: new Date(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setLoading(true);

    try {
      const res = await sendChatMessage(query);
      const botMsg: ChatMessage = {
        id: `a-${Date.now()}`,
        role: 'assistant',
        content: res.answer,
        channel: 'text',
        timestamp: new Date(),
        meta: res,
      };
      setMessages((prev) => [...prev, botMsg]);
      setSelectedTrace(res);
      setSidebarTab('trace');
      if (res.mcp_calls.some((c) => c.tool === 'create_ticket')) {
        void loadTickets();
      }
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Failed to reach helpdesk API.');
    } finally {
      setLoading(false);
    }
  };

  const handleVoiceBlob = async (blob: Blob) => {
    setErrorBanner(null);
    const pendingId = `uv-${Date.now()}`;
    const pendingUserMsg: ChatMessage = {
      id: pendingId,
      role: 'user',
      content: 'Transcribing your voice question...',
      channel: 'voice',
      timestamp: new Date(),
    };
    setMessages((prev) => [...prev, pendingUserMsg]);
    setLoading(true);
    try {
      const res = await sendVoiceMessage(blob);
      const transcript = res.transcript || '(voice message)';
      const botMsg: ChatMessage = {
        id: `av-${Date.now()}`,
        role: 'assistant',
        content: res.answer,
        channel: 'voice',
        timestamp: new Date(),
        meta: res,
      };
      setMessages((prev) => [
        ...prev.map((m) => (m.id === pendingId ? { ...m, content: transcript } : m)),
        botMsg,
      ]);
      setSelectedTrace(res);
      setSidebarTab('trace');
      if (res.mcp_calls.some((c) => c.tool === 'create_ticket')) {
        void loadTickets();
      }
      if (res.audio_base64) {
        playAudioUrl(base64ToAudioUrl(res.audio_base64, res.audio_mime), botMsg.id);
      }
    } catch (err) {
      setMessages((prev) => prev.filter((m) => m.id !== pendingId));
      setErrorBanner(err instanceof Error ? err.message : 'Voice processing failed.');
    } finally {
      setLoading(false);
    }
  };

  const dbOk = health?.database?.status === 'ok';

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-slate-950 text-slate-100">
      {/* Top Bar */}
      <header className="flex shrink-0 items-center justify-between border-b border-slate-800/80 bg-slate-900/70 px-4 py-3 backdrop-blur md:px-6">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-violet-600 shadow-lg shadow-indigo-900/40">
            <Bot className="h-5 w-5 text-white" />
          </div>
          <div>
            <h1 className="text-sm font-semibold tracking-tight text-white md:text-base">
              GoAified HR/IT Helpdesk Agent
            </h1>
            <p className="text-[11px] text-slate-400">
              LangGraph · pgvector RAG · FastMCP Postgres · Guardrails · Voice STT/TTS
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {speakingId && (
            <button
              type="button"
              onClick={stopSpeaking}
              className="inline-flex items-center gap-1.5 rounded-full border border-rose-500/40 bg-rose-500/15 px-3 py-1 text-[11px] font-medium text-rose-200 transition hover:bg-rose-500/25"
              title="Stop audio playback"
            >
              <Square className="h-3 w-3 fill-current" />
              Stop Speaking
            </button>
          )}
          <div className="hidden items-center gap-2 md:flex">
            <span
              className={`flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium ${
                dbOk
                  ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
                  : 'border-rose-500/30 bg-rose-500/10 text-rose-300'
              }`}
            >
              <span className={`h-1.5 w-1.5 rounded-full ${dbOk ? 'bg-emerald-400' : 'bg-rose-400'}`} />
              {dbOk ? `pgvector (${health?.database?.policy_chunks ?? 0} chunks)` : 'DB offline'}
            </span>
            {health && (
              <span
                className={`rounded-full border px-2.5 py-1 text-[11px] font-medium ${
                  health.llm_configured
                    ? 'border-indigo-500/30 bg-indigo-500/10 text-indigo-300'
                    : 'border-amber-500/30 bg-amber-500/10 text-amber-300'
                }`}
              >
                {health.llm_configured ? `${health.llm_provider}: ${health.llm_model}` : 'Set LLM_API_KEY in .env'}
              </span>
            )}
          </div>
          <button
            type="button"
            onClick={() => setSidebarOpen((v) => !v)}
            className="rounded-lg border border-slate-800 bg-slate-900 p-2 text-slate-300 transition hover:bg-slate-800"
            title="Toggle Agent Trace panel"
          >
            {sidebarOpen ? (
              <PanelRightClose className="h-4 w-4" />
            ) : (
              <PanelRightOpen className="h-4 w-4" />
            )}
          </button>
        </div>
      </header>

      {/* Main Split View */}
      <div className="flex min-h-0 flex-1 overflow-hidden">
        {/* Chat Column */}
        <main className="flex min-w-0 flex-1 flex-col">
          {/* Messages */}
          <div className="flex-1 overflow-y-auto px-4 py-5 md:px-8">
            <div className="mx-auto max-w-3xl space-y-5">
              {messages.map((msg) => {
                const isUser = msg.role === 'user';
                const meta = msg.meta;
                const piiCount =
                  (meta?.guardrails.input_pii_redactions.length ?? 0) +
                  (meta?.guardrails.output_pii_redactions.length ?? 0);

                return (
                  <div
                    key={msg.id}
                    className={`flex gap-3 ${isUser ? 'justify-end' : 'justify-start'}`}
                  >
                    {!isUser && (
                      <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-indigo-500/30 bg-indigo-500/10 text-indigo-300">
                        <Sparkles className="h-4 w-4" />
                      </div>
                    )}

                    <div
                      onClick={() => meta && setSelectedTrace(meta)}
                      className={`group max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed transition ${
                        isUser
                          ? 'bg-indigo-600 text-white shadow-md shadow-indigo-950/50'
                          : `cursor-pointer border bg-slate-900/80 text-slate-100 hover:border-slate-700 ${
                              meta === selectedTrace && meta
                                ? 'border-indigo-500/50 ring-1 ring-indigo-500/20'
                                : 'border-slate-800'
                            }`
                      }`}
                    >
                      {/* Channel tag for voice turns */}
                      {msg.channel === 'voice' && (
                        <div
                          className={`mb-1.5 inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-medium ${
                            isUser
                              ? 'bg-white/15 text-indigo-100'
                              : 'bg-indigo-500/15 text-indigo-300'
                          }`}
                        >
                          <Mic className="h-3 w-3" />
                          Voice {isUser ? 'Transcript' : 'Exchange'}
                        </div>
                      )}

                      <div className="whitespace-pre-wrap">{msg.content}</div>

                      {/* Metadata Badges on Assistant Messages */}
                      {!isUser && meta && (
                        <div className="mt-3 flex flex-wrap items-center gap-1.5 border-t border-slate-800/80 pt-2.5 text-[11px]">
                          {meta.status === 'blocked_injection' && (
                            <Badge icon={ShieldAlert} color="rose" text="Injection Blocked" />
                          )}
                          {meta.status === 'refused_offtopic' && (
                            <Badge icon={Ban} color="orange" text="Out of Scope" />
                          )}
                          {meta.status === 'unanswerable' && (
                            <Badge icon={HelpCircle} color="purple" text="Unanswerable" />
                          )}
                          {piiCount > 0 && (
                            <Badge icon={EyeOff} color="amber" text={`PII Redacted (${piiCount})`} />
                          )}
                          {meta.sources.length > 0 && (
                            <Badge
                              icon={BookOpen}
                              color="sky"
                              text={`${meta.sources.length} Source${meta.sources.length > 1 ? 's' : ''}`}
                            />
                          )}
                          {meta.mcp_calls.length > 0 && (
                            <Badge
                              icon={Database}
                              color="emerald"
                              text={`MCP: ${meta.mcp_calls.map((c) => c.tool).join(', ')}`}
                            />
                          )}

                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              void handleSpeakText(msg);
                            }}
                            className={`ml-auto inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[10px] font-medium transition ${
                              speakingId === msg.id
                                ? 'border-rose-500/50 bg-rose-500/15 text-rose-200 hover:bg-rose-500/25'
                                : 'border-slate-700 bg-slate-800/90 text-slate-300 hover:border-indigo-500/50 hover:text-indigo-200'
                            }`}
                            title={speakingId === msg.id ? 'Stop speaking' : 'Play spoken response via edge-tts'}
                          >
                            {speakingId === msg.id ? (
                              <>
                                <Square className="h-2.5 w-2.5 fill-current" />
                                Stop
                              </>
                            ) : (
                              <>
                                <Volume2 className="h-3 w-3" />
                                Speak
                              </>
                            )}
                          </button>
                        </div>
                      )}
                    </div>

                    {isUser && (
                      <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-slate-700 bg-slate-800 text-slate-300">
                        <User className="h-4 w-4" />
                      </div>
                    )}
                  </div>
                );
              })}

              {loading && (
                <div className="flex items-center gap-3">
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-indigo-500/30 bg-indigo-500/10 text-indigo-300">
                    <Loader2 className="h-4 w-4 animate-spin" />
                  </div>
                  <div className="rounded-2xl border border-slate-800 bg-slate-900/70 px-4 py-3 text-sm text-slate-400">
                    Running guardrails, RAG &amp; MCP checks...
                  </div>
                </div>
              )}

              <div ref={bottomRef} />
            </div>
          </div>

          {/* Error Banner */}
          {errorBanner && (
            <div className="mx-4 mb-2 flex items-center justify-between rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-2 text-xs text-rose-200 md:mx-8">
              <span>{errorBanner}</span>
              <button
                type="button"
                onClick={() => setErrorBanner(null)}
                className="ml-3 font-semibold hover:text-white"
              >
                Dismiss
              </button>
            </div>
          )}

          {/* Composer */}
          <div className="shrink-0 border-t border-slate-800/80 bg-slate-900/60 px-4 py-3 backdrop-blur md:px-8">
            <div className="mx-auto max-w-3xl">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void handleSendText();
                }}
                className="flex items-center gap-2"
              >
                <VoiceButton
                  disabled={false}
                  isProcessing={loading}
                  onRecordingComplete={(blob) => void handleVoiceBlob(blob)}
                  onError={(msg) => setErrorBanner(msg)}
                />
                <input
                  type="text"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  disabled={loading}
                  placeholder="Ask about HR/IT policies, any employee's leave or assets (by ID or name), or click mic to speak..."
                  className="h-11 flex-1 rounded-xl border border-slate-700 bg-slate-950/90 px-4 text-sm text-slate-100 placeholder-slate-500 outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 disabled:opacity-60"
                />
                <button
                  type="submit"
                  disabled={loading || !input.trim()}
                  className="flex h-11 items-center gap-1.5 rounded-xl bg-indigo-600 px-4 text-sm font-medium text-white shadow-md shadow-indigo-950/50 transition hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  <Send className="h-4 w-4" />
                  <span className="hidden sm:inline">Send</span>
                </button>
              </form>
            </div>
          </div>
        </main>

        {/* Right Trace Sidebar */}
        {sidebarOpen && (
          <div className="hidden lg:flex">
            <TraceSidebar
              activeTab={sidebarTab}
              onTabChange={setSidebarTab}
              selectedTrace={selectedTrace}
              tickets={tickets}
              loadingTickets={loadingTickets}
              onRefreshTickets={() => void loadTickets()}
            />
          </div>
        )}
      </div>
    </div>
  );
}

function Badge({
  icon: Icon,
  color,
  text,
}: {
  icon: typeof BookOpen;
  color: 'rose' | 'orange' | 'purple' | 'amber' | 'sky' | 'emerald';
  text: string;
}) {
  const palette: Record<string, string> = {
    rose: 'border-rose-500/30 bg-rose-500/10 text-rose-300',
    orange: 'border-orange-500/30 bg-orange-500/10 text-orange-300',
    purple: 'border-purple-500/30 bg-purple-500/10 text-purple-300',
    amber: 'border-amber-500/30 bg-amber-500/10 text-amber-300',
    sky: 'border-sky-500/30 bg-sky-500/10 text-sky-300',
    emerald: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300',
  };
  return (
    <span className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-medium ${palette[color]}`}>
      <Icon className="h-3 w-3" />
      {text}
    </span>
  );
}
