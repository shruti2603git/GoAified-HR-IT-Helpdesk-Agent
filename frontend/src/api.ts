import type { AgentResponse, HealthResponse, Ticket } from './types';

const API_BASE = '/api';

export async function fetchHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_BASE}/health`);
  if (!res.ok) throw new Error(`Health check failed (${res.status})`);
  return res.json();
}

export async function sendChatMessage(message: string): Promise<AgentResponse> {
  const res = await fetch(`${API_BASE}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `Request failed (${res.status})` }));
    throw new Error(err.detail || 'Chat request failed');
  }
  return res.json();
}

export async function sendVoiceMessage(audioBlob: Blob): Promise<AgentResponse> {
  const form = new FormData();
  const ext = audioBlob.type.includes('mp4') ? 'm4a' : audioBlob.type.includes('ogg') ? 'ogg' : 'webm';
  form.append('audio', audioBlob, `recording.${ext}`);

  const res = await fetch(`${API_BASE}/voice`, {
    method: 'POST',
    body: form,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `Voice request failed (${res.status})` }));
    throw new Error(err.detail || 'Voice request failed');
  }
  return res.json();
}

export async function synthesizeTts(text: string, signal?: AbortSignal): Promise<Blob> {
  const res = await fetch(`${API_BASE}/tts`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text }),
    signal,
  });
  if (!res.ok) throw new Error(`TTS failed (${res.status})`);
  return res.blob();
}

export async function fetchTickets(): Promise<Ticket[]> {
  const res = await fetch(`${API_BASE}/tickets`);
  if (!res.ok) throw new Error(`Tickets fetch failed (${res.status})`);
  const data = await res.json();
  return data.tickets || [];
}
