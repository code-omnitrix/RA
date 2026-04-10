import { create } from 'zustand';
import { ChatMessage, AgentActivity, ExecutionPlan, IntentType } from '@/types';

interface ChatStore {
  // Session
  sessionId: string | null;
  setSessionId: (id: string) => void;

  // Messages
  messages: ChatMessage[];
  addMessage: (msg: ChatMessage) => void;
  updateLastAssistantMessage: (patch: Partial<ChatMessage>) => void;
  appendDelta: (text: string) => void;

  // Agent activity
  agentActivities: AgentActivity[];
  setAgentActivity: (activity: AgentActivity) => void;
  clearActivities: () => void;

  // Plan
  currentPlan: ExecutionPlan | null;
  setCurrentPlan: (plan: ExecutionPlan | null) => void;

  // Streaming control
  isStreaming: boolean;
  setIsStreaming: (v: boolean) => void;
  /** Abort the current SSE stream. Set by sendMessage, cleared on done/stop. */
  abortStream: (() => void) | null;
  setAbortStream: (fn: (() => void) | null) => void;

  // Source exclusions – chunk_ids the user has opted out of
  excludedSources: string[];
  toggleSourceExclusion: (chunkId: string) => void;
  clearExcludedSources: () => void;

  // Web search toggle
  webSearchEnabled: boolean;
  setWebSearchEnabled: (v: boolean) => void;

  // UI state
  sidebarOpen: boolean;
  setSidebarOpen: (v: boolean) => void;
  rightPanelTab: 'sources' | 'plan' | 'activity';
  setRightPanelTab: (tab: 'sources' | 'plan' | 'activity') => void;
  lastIntent: IntentType | null;
  setLastIntent: (intent: IntentType) => void;

  /** Full reset for "New Chat" — clears everything and forces a new session. */
  resetChat: () => void;
}

export const useChatStore = create<ChatStore>((set) => ({
  sessionId: null,
  setSessionId: (id) => set({ sessionId: id }),

  messages: [],
  addMessage: (msg) =>
    set((state) => ({ messages: [...state.messages, msg] })),
  updateLastAssistantMessage: (patch) =>
    set((state) => {
      const msgs = [...state.messages];
      const idx = msgs.map((m) => m.role).lastIndexOf('assistant');
      if (idx >= 0) msgs[idx] = { ...msgs[idx], ...patch };
      return { messages: msgs };
    }),
  appendDelta: (text) =>
    set((state) => {
      const msgs = [...state.messages];
      const idx = msgs.map((m) => m.role).lastIndexOf('assistant');
      if (idx >= 0) {
        msgs[idx] = { ...msgs[idx], content: msgs[idx].content + text };
      }
      return { messages: msgs };
    }),

  agentActivities: [],
  setAgentActivity: (activity) =>
    set((state) => {
      const existing = state.agentActivities.findIndex(
        (a) => a.agent === activity.agent
      );
      const updated = [...state.agentActivities];
      if (existing >= 0) updated[existing] = activity;
      else updated.push(activity);
      return { agentActivities: updated };
    }),
  clearActivities: () => set({ agentActivities: [] }),

  currentPlan: null,
  setCurrentPlan: (plan) => set({ currentPlan: plan }),

  isStreaming: false,
  setIsStreaming: (v) => set({ isStreaming: v }),

  abortStream: null,
  setAbortStream: (fn) => set({ abortStream: fn }),

  excludedSources: [],
  toggleSourceExclusion: (chunkId) =>
    set((state) => ({
      excludedSources: state.excludedSources.includes(chunkId)
        ? state.excludedSources.filter((id) => id !== chunkId)
        : [...state.excludedSources, chunkId],
    })),
  clearExcludedSources: () => set({ excludedSources: [] }),

  webSearchEnabled: false,
  setWebSearchEnabled: (v) => set({ webSearchEnabled: v }),

  sidebarOpen: true,
  setSidebarOpen: (v) => set({ sidebarOpen: v }),
  rightPanelTab: 'sources',
  setRightPanelTab: (tab) => set({ rightPanelTab: tab }),
  lastIntent: null,
  setLastIntent: (intent) => set({ lastIntent: intent }),

  resetChat: () =>
    set({
      messages: [],
      currentPlan: null,
      agentActivities: [],
      sessionId: null,
      excludedSources: [],
      abortStream: null,
      isStreaming: false,
      webSearchEnabled: false,
      rightPanelTab: 'sources',
    }),
}));
