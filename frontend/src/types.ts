export type AgentStatus =
  | 'answered'
  | 'blocked_injection'
  | 'refused_offtopic'
  | 'unanswerable'
  | 'error';

export interface RagSource {
  source_file: string;
  doc_title: string;
  doc_id?: string | null;
  section: string;
  similarity: number;
  excerpt: string;
}

export interface McpCallTrace {
  tool: string;
  arguments: Record<string, unknown>;
  result: Record<string, unknown>;
  is_error: boolean;
  latency_ms: number;
}

export interface PiiRedaction {
  type: string;
  replacement: string;
}

export interface GuardrailInfo {
  injection_blocked: boolean;
  offtopic_blocked: boolean;
  input_pii_redactions: PiiRedaction[];
  output_pii_redactions: PiiRedaction[];
  notes: string[];
}

export interface AgentResponse {
  answer: string;
  channel: 'text' | 'voice';
  status: AgentStatus;
  sanitized_query: string;
  sources: RagSource[];
  mcp_calls: McpCallTrace[];
  guardrails: GuardrailInfo;
  intent?: string | null;
  llm_calls: number;
  latency_ms: number;
  transcript?: string;
  audio_base64?: string;
  audio_mime?: string;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  channel: 'text' | 'voice';
  timestamp: Date;
  meta?: AgentResponse;
}

export interface Ticket {
  ticket_id: string;
  employee_id: string | null;
  category: 'HR' | 'IT';
  priority: 'low' | 'medium' | 'high' | 'urgent';
  title: string;
  description: string;
  status: string;
  created_at: string;
}

export interface HealthResponse {
  status: string;
  llm_provider: string;
  llm_model: string;
  llm_configured: boolean;
  stt_model: string;
  tts_voice: string;
  embedding_model: string;
  database: {
    status: string;
    employees?: number;
    policy_chunks?: number;
    tickets?: number;
    error?: string;
  };
}
