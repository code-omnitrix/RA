'use client';

import React from 'react';
import { clsx } from 'clsx';
import { BookOpen, Map as MapIcon, Activity, RefreshCw } from 'lucide-react';
import { useChatStore } from '@/store/chatStore';
import CitationCard from './CitationCard';
import PlanView from './PlanView';
import AgentActivityPanel from './AgentActivityPanel';

const TABS = [
  { id: 'sources' as const, label: 'Sources', icon: BookOpen },
  { id: 'plan' as const, label: 'Plan', icon: MapIcon },
  { id: 'activity' as const, label: 'Activity', icon: Activity },
];

interface Props {
  onExecutePlan?: () => void;
  isExecuting?: boolean;
}

export default function RightPanel({ onExecutePlan, isExecuting }: Props) {
  const {
    rightPanelTab, setRightPanelTab,
    messages, currentPlan, agentActivities,
    excludedSources, clearExcludedSources,
    isStreaming,
  } = useChatStore();

  // Preserve citations across the full active chat session.
  const sessionCitations = Array.from(
    new Map(
      [...messages]
        .filter((m) => m.role === 'assistant' && !m.isStreaming)
        .reverse()
        .flatMap((m) => m.citations)
        .map((citation) => [citation.chunk_id, citation])
    ).values()
  );

  const excludedCount = sessionCitations.filter((c) =>
    excludedSources.includes(c.chunk_id)
  ).length;

  return (
    <aside className="w-80 flex flex-col h-full bg-surface border-l border-border">
      {/* Tabs */}
      <div className="flex border-b border-border">
        {TABS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            onClick={() => setRightPanelTab(id)}
            className={clsx(
              'flex-1 flex flex-col items-center gap-1 py-3 text-xs transition-colors border-b-2',
              rightPanelTab === id
                ? 'border-accent text-accent'
                : 'border-transparent text-text-muted hover:text-text-secondary',
            )}
          >
            <Icon size={14} />
            {label}
          </button>
        ))}
      </div>

      {/* Panel content */}
      <div className="flex-1 overflow-y-auto p-3">
        {rightPanelTab === 'sources' && (
          <div className="space-y-2">
            {isStreaming && sessionCitations.length === 0 ? (
              <p className="text-xs text-text-muted text-center py-8 animate-pulse">
                Retrieving sources…
              </p>
            ) : sessionCitations.length === 0 ? (
              <p className="text-xs text-text-muted text-center py-8">
                Session sources will accumulate here as the conversation progresses.
              </p>
            ) : (
              <>
                <div className="flex items-center justify-between mb-2">
                  <p className="text-xs text-text-muted">
                    {sessionCitations.length} session source{sessionCitations.length !== 1 ? 's' : ''}
                    {excludedCount > 0 && (
                      <span className="ml-1 text-warning">
                        · {excludedCount} excluded
                      </span>
                    )}
                  </p>
                  {excludedCount > 0 && (
                    <button
                      onClick={clearExcludedSources}
                      title="Re-include all sources"
                      className="flex items-center gap-1 text-[10px] text-text-muted hover:text-accent transition-colors"
                    >
                      <RefreshCw size={10} />
                      Reset
                    </button>
                  )}
                </div>
                {sessionCitations.map((c, i) => (
                  <CitationCard key={c.chunk_id} citation={c} index={i + 1} />
                ))}
              </>
            )}
          </div>
        )}

        {rightPanelTab === 'plan' && (
          <div>
            {!currentPlan ? (
              <p className="text-xs text-text-muted text-center py-8">
                Ask ARIA to build or design something to see a plan here.
              </p>
            ) : (
              <PlanView
                plan={currentPlan}
                onExecute={onExecutePlan}
                isExecuting={isExecuting}
              />
            )}
          </div>
        )}

        {rightPanelTab === 'activity' && (
          <AgentActivityPanel activities={agentActivities} />
        )}
      </div>
    </aside>
  );
}
