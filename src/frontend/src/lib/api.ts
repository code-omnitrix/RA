/**
 * SSE-based chat API client.
 * Parses the event stream and dispatches callbacks per event type.
 */

import { SSEEventType, ChatMessage, ExecutionPlan } from '@/types';

const API_BASE = '/api';

export interface StreamCallbacks {
  onSession?: (sessionId: string) => void;
  onIntent?: (intent: string, score: number) => void;
  onAgentActivity?: (agent: string, status: string) => void;
  onDelta?: (text: string) => void;
  onPlan?: (plan: ExecutionPlan) => void;
  onStepStart?: (stepId: number, title: string) => void;
  onStepDone?: (stepId: number, status: string, output: string) => void;
  onDone?: (data: {
    citations: unknown[];
    confidence: string;
    show_plan_button: boolean;
    plan_id?: string;
    faq?: string[];
  }) => void;
  onError?: (message: string) => void;
}

export async function streamChat(
  message: string,
  history: ChatMessage[],
  sessionId: string | null,
  callbacks: StreamCallbacks,
  executePlan = false,
  approvedPlanId?: string,
  signal?: AbortSignal,
  excludedSources?: string[],
  webSearch?: boolean,
): Promise<void> {
  const body = JSON.stringify({
    message,
    history: history.slice(-10), // send last 10 for context
    session_id: sessionId,
    execute_plan: executePlan,
    approved_plan_id: approvedPlanId,
    excluded_sources: excludedSources ?? [],
    web_search: webSearch ?? false,
  });

  let resp: Response;
  try {
    resp = await fetch(`${API_BASE}/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body,
      signal,
    });
  } catch (e) {
    if ((e as Error).name === 'AbortError') return; // user cancelled
    callbacks.onError?.(`Network error: ${(e as Error).message}`);
    return;
  }

  if (!resp.ok) {
    callbacks.onError?.(`HTTP ${resp.status}: ${resp.statusText}`);
    return;
  }

  const reader = resp.body?.getReader();
  if (!reader) {
    callbacks.onError?.('No response body');
    return;
  }

  const decoder = new TextDecoder();
  let buffer = '';

  try {
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const events = buffer.split('\n\n');
    buffer = events.pop() ?? '';

    for (const raw of events) {
      if (!raw.trim()) continue;
      const lines = raw.split('\n');
      let eventType: SSEEventType = 'delta';
      let dataStr = '';

      for (const line of lines) {
        if (line.startsWith('event: ')) {
          eventType = line.slice(7).trim() as SSEEventType;
        } else if (line.startsWith('data: ')) {
          dataStr = line.slice(6).trim();
        }
      }

      try {
        const data = JSON.parse(dataStr);
        switch (eventType) {
          case 'session':
            callbacks.onSession?.(data.session_id);
            break;
          case 'intent':
            callbacks.onIntent?.(data.intent, data.score);
            break;
          case 'agent_activity':
            callbacks.onAgentActivity?.(data.agent, data.status);
            break;
          case 'delta':
            callbacks.onDelta?.(data.text ?? '');
            break;
          case 'plan':
            callbacks.onPlan?.(data as ExecutionPlan);
            break;
          case 'step_start':
            callbacks.onStepStart?.(data.step_id, data.title);
            break;
          case 'step_done':
            callbacks.onStepDone?.(data.step_id, data.status, data.output ?? '');
            break;
          case 'done':
            callbacks.onDone?.(data as Parameters<NonNullable<StreamCallbacks['onDone']>>[0]);
            break;
          case 'error':
            callbacks.onError?.(data.message ?? 'Unknown error');
            break;
        }
      } catch {
        // Malformed JSON — ignore
      }
    }
  }
  } catch (e) {
    if ((e as Error).name === 'AbortError') return; // user cancelled — stop silently
    throw e;
  }
}

export async function constructPlan(sessionId: string, goal: string) {
  const resp = await fetch(`${API_BASE}/plan/construct`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, goal }),
  });
  if (!resp.ok) throw new Error(`Plan construction failed: ${resp.statusText}`);
  return resp.json();
}

export async function executePlan(sessionId: string, plan: ExecutionPlan, callbacks: StreamCallbacks) {
  const resp = await fetch(`${API_BASE}/plan/execute`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, plan_id: plan.id, plan }),
  });
  if (!resp.ok) {
    callbacks.onError?.(`Execution failed: ${resp.statusText}`);
    return;
  }
  // same SSE parsing as above
  const reader = resp.body?.getReader();
  if (!reader) return;
  const decoder = new TextDecoder();
  let buf = '';
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    const events = buf.split('\n\n');
    buf = events.pop() ?? '';
    for (const raw of events) {
      if (!raw.trim()) continue;
      const lines = raw.split('\n');
      let eventType: SSEEventType = 'delta';
      let dataStr = '';
      for (const line of lines) {
        if (line.startsWith('event: ')) eventType = line.slice(7).trim() as SSEEventType;
        else if (line.startsWith('data: ')) dataStr = line.slice(6).trim();
      }
      try {
        const data = JSON.parse(dataStr);
        switch (eventType) {
          case 'agent_activity': callbacks.onAgentActivity?.(data.agent, data.status); break;
          case 'delta': callbacks.onDelta?.(data.text ?? ''); break;
          case 'step_start': callbacks.onStepStart?.(data.step_id, data.title); break;
          case 'step_done': callbacks.onStepDone?.(data.step_id, data.status, data.output ?? ''); break;
          case 'done': callbacks.onDone?.(data); break;
          case 'error': callbacks.onError?.(data.message); break;
        }
      } catch { /* ignore */ }
    }
  }
}

export async function uploadDocument(file: File): Promise<{
  filename: string;
  chunks_ingested: number;
  total_chars: number;
}> {
  const formData = new FormData();
  formData.append('file', file);
  const resp = await fetch(`${API_BASE}/documents/upload`, {
    method: 'POST',
    body: formData,
  });
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({ detail: resp.statusText }));
    throw new Error(err.detail || resp.statusText);
  }
  return resp.json();
}
