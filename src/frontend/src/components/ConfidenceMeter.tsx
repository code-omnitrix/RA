'use client';

import React from 'react';
import { clsx } from 'clsx';
import { ConfidenceLevel } from '@/types';

interface Props {
  confidence: ConfidenceLevel;
  citationCount: number;
}

export default function ConfidenceMeter({ confidence, citationCount }: Props) {
  const score = confidence === 'high' ? 87 : confidence === 'medium' ? 62 : 38;
  const color =
    confidence === 'high' ? '#22c55e' : confidence === 'medium' ? '#f59e0b' : '#ef4444';
  const label = confidence === 'high' ? 'High' : confidence === 'medium' ? 'Medium' : 'Low';

  return (
    <div className="flex items-center gap-3 text-xs text-text-secondary">
      <div className="flex items-center gap-1.5">
        <div className="relative w-20 h-1.5 bg-surface-3 rounded-full overflow-hidden">
          <div
            className="absolute left-0 top-0 h-full rounded-full transition-all duration-700"
            style={{ width: `${score}%`, background: color }}
          />
        </div>
        <span style={{ color }} className="font-semibold">
          {label} ({score}%)
        </span>
      </div>
      {citationCount > 0 && (
        <>
          <span className="text-text-muted">·</span>
          <span>{citationCount} source{citationCount !== 1 ? 's' : ''} verified</span>
        </>
      )}
    </div>
  );
}
