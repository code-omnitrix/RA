'use client';

import React from 'react';
import { clsx } from 'clsx';
import { Loader2, CheckCircle, XCircle } from 'lucide-react';
import { AgentActivity } from '@/types';

const AGENT_LABELS: Record<string, string> = {
  retrieval: 'Retrieval Agent',
  planner: 'Planner Agent',
  executor: 'Executor Agent',
  critic: 'Critic Agent',
  researcher: 'Research Agent',
  answering: 'Answer Generation',
};

interface Props {
  activities: AgentActivity[];
}

export default function AgentActivityPanel({ activities }: Props) {
  if (activities.length === 0) return null;

  return (
    <div className="space-y-1.5 animate-fade-in">
      <p className="text-xs font-medium text-text-muted uppercase tracking-wider mb-2">
        Agent Activity
      </p>
      {activities.map((a) => (
        <div
          key={a.agent}
          className={clsx(
            'flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs transition-all',
            a.status === 'running' ? 'bg-accent/5 border border-accent/20' :
            a.status === 'complete' ? 'bg-success/5 border border-success/20' :
            a.status === 'failed' ? 'bg-error/5 border border-error/20' :
            'bg-surface-2 border border-border',
          )}
        >
          {a.status === 'running' && (
            <Loader2 size={13} className="text-accent animate-spin flex-shrink-0" />
          )}
          {a.status === 'complete' && (
            <CheckCircle size={13} className="text-success flex-shrink-0" />
          )}
          {a.status === 'failed' && (
            <XCircle size={13} className="text-error flex-shrink-0" />
          )}
          {a.status === 'idle' && (
            <div className="w-3 h-3 rounded-full bg-text-muted flex-shrink-0" />
          )}
          <span
            className={clsx(
              'font-medium',
              a.status === 'running' ? 'text-accent' :
              a.status === 'complete' ? 'text-success' :
              a.status === 'failed' ? 'text-error' :
              'text-text-secondary',
            )}
          >
            {AGENT_LABELS[a.agent] ?? a.agent}
          </span>
          {a.status === 'running' && (
            <span className="text-text-muted agent-pulse ml-auto">processing…</span>
          )}
          {a.status === 'complete' && (
            <span className="text-text-muted ml-auto">done</span>
          )}
        </div>
      ))}
    </div>
  );
}
