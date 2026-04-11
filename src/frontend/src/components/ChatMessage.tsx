'use client';

import React, { useEffect, useRef } from 'react';
import { clsx } from 'clsx';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import { User, Cpu } from 'lucide-react';
import { ChatMessage as ChatMessageType } from '@/types';
import CitationCard from './CitationCard';
import ConfidenceMeter from './ConfidenceMeter';
import PlanView from './PlanView';

interface Props {
  message: ChatMessageType;
  onExecutePlan?: () => void;
  isExecuting?: boolean;
  onFaqClick?: (faq: string) => void;
}

export default function ChatMessage({ message, onExecutePlan, isExecuting, onFaqClick }: Props) {
  const isUser = message.role === 'user';

  return (
    <div
      className={clsx(
        'flex gap-3 px-4 py-4 animate-slide-up',
        isUser ? 'flex-row-reverse' : 'flex-row',
      )}
    >
      {/* Avatar */}
      <div
        className={clsx(
          'w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 mt-0.5',
          isUser ? 'bg-surface-3' : 'bg-accent/20',
        )}
      >
        {isUser ? (
          <User size={15} className="text-text-secondary" />
        ) : (
          <Cpu size={15} className="text-accent" />
        )}
      </div>

      {/* Bubble */}
      <div className={clsx('flex flex-col gap-2 max-w-[85%]', isUser && 'items-end')}>
        <div
          className={clsx(
            'rounded-2xl px-4 py-3',
            isUser
              ? 'bg-surface-2 text-text-primary rounded-tr-sm'
              : 'bg-transparent text-text-primary rounded-tl-sm',
          )}
        >
          {isUser ? (
            <p className="text-sm leading-relaxed">{message.content}</p>
          ) : (
            <div className="prose prose-sm max-w-none">
              <ReactMarkdown
                remarkPlugins={[remarkGfm, remarkMath]}
                rehypePlugins={[rehypeKatex]}
              >
                {message.content || ''}
              </ReactMarkdown>
              {message.isStreaming && (
                <span className="streaming-cursor" />
              )}
            </div>
          )}
        </div>

        {/* Plan button */}
        {message.show_plan_button && !isUser && (
          <button
            onClick={onExecutePlan}
            disabled={isExecuting}
            className={clsx(
              'flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold transition-all',
              'bg-accent hover:bg-accent-hover text-white border border-accent/50 shadow-lg',
              isExecuting && 'opacity-60 cursor-not-allowed',
            )}
          >
            <span>▶</span>
            {isExecuting ? 'Executing Plan…' : 'Execute Plan'}
          </button>
        )}

        {/* Inline plan view if attached */}
        {message.plan && !isUser && (
          <div className="w-full mt-1 bg-surface-2 rounded-xl p-4 border border-border">
            <PlanView
              plan={message.plan}
              onExecute={onExecutePlan}
              isExecuting={isExecuting}
            />
          </div>
        )}

        {/* Confidence meter */}
        {message.confidence && !isUser && (
          <ConfidenceMeter
            confidence={message.confidence}
            citationCount={message.citations.length}
          />
        )}

        {/* Citations */}
        {message.citations.length > 0 && !isUser && (
          <div className="w-full space-y-1.5">
            <p className="text-xs font-medium text-text-muted uppercase tracking-wider">
              Sources
            </p>
            {message.citations.map((c, i) => (
              <CitationCard key={c.chunk_id} citation={c} index={i + 1} />
            ))}
          </div>
        )}

        {/* FAQ suggestions */}
        {message.faq && message.faq.length > 0 && !isUser && (
          <div className="w-full space-y-1.5">
            <p className="text-xs font-medium text-text-muted uppercase tracking-wider">
              Suggested follow-ups
            </p>
            <div className="flex flex-col gap-1">
              {message.faq.map((q) => (
                <button
                  key={q}
                  onClick={() => onFaqClick?.(q)}
                  className="text-left text-xs text-accent hover:text-accent-hover bg-accent/5 hover:bg-accent/10 px-3 py-1.5 rounded-lg border border-accent/20 transition-colors"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
