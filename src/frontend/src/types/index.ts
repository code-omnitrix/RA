// Shared TypeScript types matching backend Pydantic schemas

export type IntentType = 'QUERY' | 'RESEARCH' | 'PLAN_REQUIRED' | 'EXECUTION';
export type ConfidenceLevel = 'high' | 'medium' | 'low';
export type StepStatus = 'pending' | 'running' | 'complete' | 'failed';

export interface Citation {
  chunk_id: string;
  source_title: string;
  source_url?: string;
  excerpt: string;
  similarity: number;
  confidence: ConfidenceLevel;
}

export interface PlanStep {
  id: number;
  title: string;
  description: string;
  tools: string[];
  dependencies: number[];
  estimated_minutes: number;
  status: StepStatus;
  output?: string;
  critic_approved: boolean;
}

export interface ExecutionPlan {
  id: string;
  goal: string;
  steps: PlanStep[];
  total_estimated_minutes: number;
  mode: string;
  created_at: string;
  approved: boolean;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  timestamp: string;
  citations: Citation[];
  confidence?: ConfidenceLevel;
  show_plan_button: boolean;
  intent_score: number;
  isStreaming?: boolean;
  plan?: ExecutionPlan;
  faq?: string[];
}

export interface AgentActivity {
  agent: string;
  status: 'idle' | 'running' | 'complete' | 'failed';
}

export type SSEEventType =
  | 'session' | 'intent' | 'agent_activity' | 'delta'
  | 'plan' | 'step_start' | 'step_done' | 'done' | 'error';

export interface SSEEvent {
  event: SSEEventType;
  data: Record<string, unknown>;
}
