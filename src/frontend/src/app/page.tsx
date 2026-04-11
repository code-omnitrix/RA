'use client';

import React, { useEffect, useRef, useCallback, useState } from 'react';
import { useChatStore } from '@/store/chatStore';
import { streamChat } from '@/lib/api';
import { ChatMessage as ChatMessageType, ExecutionPlan } from '@/types';
import Sidebar from '@/components/Sidebar';
import RightPanel from '@/components/RightPanel';
import ChatMessage from '@/components/ChatMessage';
import ChatInput from '@/components/ChatInput';
import AgentActivityPanel from '@/components/AgentActivityPanel';

// Inline tiny uuid shim if not installed
function uid() {
  return Math.random().toString(36).slice(2) + Date.now().toString(36);
}

export default function HomePage() {
  const {
    messages, addMessage, appendDelta, updateLastAssistantMessage,
    sessionId, setSessionId,
    isStreaming, setIsStreaming,
    setAgentActivity, clearActivities,
    setCurrentPlan, currentPlan,
    setRightPanelTab, agentActivities,
    setLastIntent, setAbortStream,
    excludedSources, webSearchEnabled,
  } = useChatStore();

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const [isExecuting, setIsExecuting] = useState(false);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const sendMessage = useCallback(
    async (text: string, executePlan = false, approvedPlanId?: string) => {
      if (isStreaming) return;

      // Add user message
      const userMsg: ChatMessageType = {
        id: uid(),
        role: 'user',
        content: text,
        timestamp: new Date().toISOString(),
        citations: [],
        show_plan_button: false,
        intent_score: 0,
      };
      addMessage(userMsg);

      // Placeholder assistant message
      const assistantMsg: ChatMessageType = {
        id: uid(),
        role: 'assistant',
        content: '',
        timestamp: new Date().toISOString(),
        citations: [],
        show_plan_button: false,
        intent_score: 0,
        isStreaming: true,
      };
      addMessage(assistantMsg);
      setIsStreaming(true);
      clearActivities();
      setRightPanelTab('activity');

      // Create an abort controller so the stop button can cancel the stream
      const controller = new AbortController();
      setAbortStream(() => controller.abort());

      await streamChat(
        text,
        messages.filter((m) => !m.isStreaming),
        sessionId,
        {
          onSession: (sid) => setSessionId(sid),
          onIntent: (intent, score) => {
            setLastIntent(intent as import('@/types').IntentType);
            if (intent === 'PLAN_REQUIRED' || intent === 'RESEARCH') {
              setRightPanelTab('activity');
            }
          },
          onAgentActivity: (agent, status) => {
            setAgentActivity({ agent, status: status as 'idle' | 'running' | 'complete' | 'failed' });
          },
          onDelta: (chunk) => appendDelta(chunk),
          onPlan: (plan) => {
            setCurrentPlan(plan as ExecutionPlan);
            setRightPanelTab('plan');
            updateLastAssistantMessage({ plan: plan as ExecutionPlan });
          },
          onDone: (data) => {
            updateLastAssistantMessage({
              citations: data.citations as ChatMessageType['citations'],
              confidence: data.confidence as ChatMessageType['confidence'],
              show_plan_button: data.show_plan_button,
              faq: data.faq,
              isStreaming: false,
            });
            if (data.citations && (data.citations as unknown[]).length > 0) {
              setRightPanelTab('sources');
            }
            setIsStreaming(false);
            setAbortStream(null);
          },
          onError: (msg) => {
            updateLastAssistantMessage({
              content: `⚠️ ${msg}`,
              isStreaming: false,
            });
            setIsStreaming(false);
            setAbortStream(null);
          },
        },
        executePlan,
        approvedPlanId,
        controller.signal,
        excludedSources,
        webSearchEnabled,
      );
    },
    [
      isStreaming, messages, sessionId,
      addMessage, appendDelta, updateLastAssistantMessage,
      setIsStreaming, clearActivities, setAgentActivity,
      setCurrentPlan, setRightPanelTab, setLastIntent, setSessionId,
      setAbortStream, excludedSources, webSearchEnabled,
    ],
  );

  const handleExecutePlan = useCallback(async () => {
    if (!currentPlan || isExecuting) return;
    setIsExecuting(true);
    setRightPanelTab('plan');
    await sendMessage(`Execute the plan: ${currentPlan.goal}`, true, currentPlan.id);
    setIsExecuting(false);
  }, [currentPlan, isExecuting, sendMessage, setRightPanelTab]);

  const handleFaqClick = useCallback((faq: string) => {
    sendMessage(faq);
  }, [sendMessage]);

  return (
    <div className="flex h-screen overflow-hidden">
      <Sidebar />

      {/* Main area */}
      <main className="flex-1 flex flex-col min-w-0 bg-background">
        {/* Header */}
        <header className="flex items-center justify-between px-6 py-3 border-b border-border bg-surface/50 backdrop-blur-sm">
          <div className="flex items-center gap-3">
            <h1 className="text-sm font-semibold text-text-primary">RA 1</h1>
            <span className="text-xs text-text-muted">Research Assistant One</span>
          </div>
          {isStreaming && (
            <div className="flex items-center gap-2">
              <div className="w-2 h-2 rounded-full bg-accent animate-pulse" />
              <span className="text-xs text-accent">Thinking…</span>
            </div>
          )}
        </header>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto">
          {messages.length === 0 ? (
            <div className="flex flex-col items-center justify-center h-full gap-6 px-8">
              <div className="w-16 h-16 rounded-2xl bg-accent/10 border border-accent/20 flex items-center justify-center">
                <span className="text-3xl font-bold text-accent">R</span>
              </div>
              <div className="text-center space-y-2">
                <h2 className="text-xl font-semibold text-text-primary">
                  Welcome to RA 1
                </h2>
                <p className="text-sm text-text-secondary max-w-md">
                  RA 1 Research Assistant One helps with research, questions, and planning.
                  Ask questions, request research,
                  or let me build a step-by-step execution plan for complex tasks.
                </p>
              </div>
              <div className="grid grid-cols-2 gap-2 w-full max-w-lg">
                {[
                  'Explain how multi-agent systems work',
                  'Build a FastAPI app with authentication',
                  'Compare LangChain vs LlamaIndex',
                  'Research recent advances in RAG techniques',
                ].map((prompt) => (
                  <button
                    key={prompt}
                    onClick={() => sendMessage(prompt)}
                    className="text-left px-4 py-3 rounded-xl bg-surface-2 hover:bg-surface-3 border border-border text-sm text-text-secondary hover:text-text-primary transition-colors"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="max-w-4xl mx-auto py-4 space-y-1">
              {messages.map((msg) => (
                <ChatMessage
                  key={msg.id}
                  message={msg}
                  onExecutePlan={handleExecutePlan}
                  isExecuting={isExecuting}
                  onFaqClick={handleFaqClick}
                />
              ))}
              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        {/* Live agent activity bar during streaming */}
        {isStreaming && agentActivities.length > 0 && (
          <div className="px-6 py-2 border-t border-border/50 bg-surface/30">
            <div className="max-w-4xl mx-auto flex items-center gap-3 overflow-x-auto">
              {agentActivities
                .filter((a) => a.status === 'running')
                .map((a) => (
                  <div
                    key={a.agent}
                    className="flex items-center gap-1.5 text-xs text-accent whitespace-nowrap"
                  >
                    <div className="w-1.5 h-1.5 rounded-full bg-accent animate-pulse" />
                    {a.agent}
                  </div>
                ))}
            </div>
          </div>
        )}

        <ChatInput onSend={sendMessage} disabled={false} />
      </main>

      <RightPanel onExecutePlan={handleExecutePlan} isExecuting={isExecuting} />
    </div>
  );
}
