'use client';

import React, { useState } from 'react';
import { clsx } from 'clsx';
import { ChevronDown, ChevronUp, ExternalLink, EyeOff, Eye } from 'lucide-react';
import { Citation, ConfidenceLevel } from '@/types';
import { useChatStore } from '@/store/chatStore';

function confidenceBadge(c: ConfidenceLevel) {
  const base = 'text-xs px-1.5 py-0.5 rounded font-medium';
  if (c === 'high') return clsx(base, 'bg-success/10 text-success');
  if (c === 'medium') return clsx(base, 'bg-warning/10 text-warning');
  return clsx(base, 'bg-error/10 text-error');
}

interface Props {
  citation: Citation;
  index: number;
}

export default function CitationCard({ citation, index }: Props) {
  const [expanded, setExpanded] = useState(false);
  const { excludedSources, toggleSourceExclusion } = useChatStore();
  const isExcluded = excludedSources.includes(citation.chunk_id);

  return (
    <div
      className={clsx(
        'border rounded-lg overflow-hidden text-xs animate-fade-in transition-opacity',
        isExcluded ? 'border-border/40 opacity-50' : 'border-border',
      )}
    >
      <div className="w-full flex items-center gap-2 px-3 py-2 bg-surface-2 text-left">
        {/* Index badge */}
        <span
          className={clsx(
            'w-5 h-5 rounded-full flex items-center justify-center font-bold text-[10px] flex-shrink-0',
            isExcluded ? 'bg-surface-3 text-text-muted' : 'bg-accent/20 text-accent',
          )}
        >
          {index}
        </span>

        {/* Title — clicking expands */}
        <button
          onClick={() => setExpanded(!expanded)}
          className="flex-1 flex items-center gap-2 min-w-0 text-left"
        >
          <span
            className={clsx(
              'flex-1 truncate font-medium',
              isExcluded ? 'text-text-muted line-through' : 'text-text-secondary',
            )}
          >
            {citation.source_title}
          </span>
          <span className={confidenceBadge(citation.confidence)}>
            {Math.round(citation.similarity * 100)}%
          </span>
          {expanded ? (
            <ChevronUp size={12} className="text-text-muted flex-shrink-0" />
          ) : (
            <ChevronDown size={12} className="text-text-muted flex-shrink-0" />
          )}
        </button>

        {/* Exclude / include toggle */}
        <button
          onClick={() => toggleSourceExclusion(citation.chunk_id)}
          title={isExcluded ? 'Re-include this source' : 'Exclude this source from future answers'}
          className={clsx(
            'flex-shrink-0 p-1 rounded hover:bg-surface-3 transition-colors',
            isExcluded ? 'text-warning' : 'text-text-muted hover:text-text-secondary',
          )}
        >
          {isExcluded ? <Eye size={12} /> : <EyeOff size={12} />}
        </button>
      </div>

      {expanded && (
        <div className="px-3 py-2 bg-surface space-y-2">
          {isExcluded && (
            <p className="text-[10px] text-warning bg-warning/5 border border-warning/20 rounded px-2 py-1">
              Excluded — this source won't be used in future answers.
            </p>
          )}
          <p className="text-text-secondary leading-relaxed line-clamp-4">
            {citation.excerpt}
          </p>
          {citation.source_url && (
            <a
              href={citation.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-1 text-accent hover:text-accent-hover transition-colors"
            >
              <ExternalLink size={11} />
              <span className="truncate">{citation.source_url}</span>
            </a>
          )}
        </div>
      )}
    </div>
  );
}
