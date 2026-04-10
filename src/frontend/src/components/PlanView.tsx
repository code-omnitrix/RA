'use client';

import React, { useState } from 'react';
import { clsx } from 'clsx';
import { Play, ChevronDown, ChevronUp, Clock, CheckCircle, XCircle, Loader2 } from 'lucide-react';
import { ExecutionPlan, PlanStep, StepStatus } from '@/types';

function StepIcon({ status }: { status: StepStatus }) {
  if (status === 'complete') return <CheckCircle size={14} className="text-success" />;
  if (status === 'failed') return <XCircle size={14} className="text-error" />;
  if (status === 'running') return <Loader2 size={14} className="text-accent animate-spin" />;
  return <div className="w-3.5 h-3.5 rounded-full border-2 border-border" />;
}

function StepCard({ step, index }: { step: PlanStep; index: number }) {
  const [open, setOpen] = useState(false);

  return (
    <div
      className={clsx(
        'border rounded-lg overflow-hidden transition-colors',
        step.status === 'running' ? 'border-accent/50 bg-accent/5' :
        step.status === 'complete' ? 'border-success/30 bg-success/5' :
        step.status === 'failed' ? 'border-error/30 bg-error/5' :
        'border-border bg-surface-2',
      )}
    >
      <button
        onClick={() => setOpen(!open)}
        className="w-full flex items-center gap-3 px-3 py-2.5 text-left"
      >
        <StepIcon status={step.status} />
        <span className="flex-1 text-sm font-medium text-text-primary">
          {index}. {step.title}
        </span>
        <div className="flex items-center gap-2 text-xs text-text-muted">
          {step.tools.length > 0 && (
            <span className="bg-surface-3 px-1.5 py-0.5 rounded">
              {step.tools.join(', ')}
            </span>
          )}
          <Clock size={11} />
          <span>{step.estimated_minutes}m</span>
          {open ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
        </div>
      </button>

      {open && (
        <div className="px-4 pb-3 space-y-2 border-t border-border/50">
          <p className="text-xs text-text-secondary pt-2">{step.description}</p>
          {step.output && (
            <div className="mt-2">
              <p className="text-xs font-medium text-text-muted mb-1">Output:</p>
              <pre className="text-xs bg-surface p-2 rounded border border-border overflow-auto max-h-32 text-text-secondary whitespace-pre-wrap">
                {step.output.slice(0, 500)}{step.output.length > 500 ? '...' : ''}
              </pre>
            </div>
          )}
          {step.dependencies.length > 0 && (
            <p className="text-xs text-text-muted">
              Depends on: Step{step.dependencies.length > 1 ? 's' : ''} {step.dependencies.join(', ')}
            </p>
          )}
        </div>
      )}
    </div>
  );
}

interface Props {
  plan: ExecutionPlan;
  onExecute?: () => void;
  isExecuting?: boolean;
}

export default function PlanView({ plan, onExecute, isExecuting }: Props) {
  return (
    <div className="space-y-3 animate-slide-up">
      {/* Header */}
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-text-primary">{plan.goal}</h3>
          <p className="text-xs text-text-muted mt-0.5">
            {plan.steps.length} steps · ~{plan.total_estimated_minutes} min
          </p>
        </div>
        {onExecute && (
          <button
            onClick={onExecute}
            disabled={isExecuting}
            className={clsx(
              'flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors flex-shrink-0',
              isExecuting
                ? 'bg-surface-3 text-text-muted cursor-not-allowed'
                : 'bg-accent hover:bg-accent-hover text-white',
            )}
          >
            {isExecuting ? (
              <Loader2 size={12} className="animate-spin" />
            ) : (
              <Play size={12} />
            )}
            {isExecuting ? 'Running...' : 'Execute Plan'}
          </button>
        )}
      </div>

      {/* Steps */}
      <div className="space-y-2">
        {plan.steps.map((step, i) => (
          <StepCard key={step.id} step={step} index={i + 1} />
        ))}
      </div>
    </div>
  );
}
