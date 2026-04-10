'use client';

import React, { useState, useRef, useCallback } from 'react';
import { clsx } from 'clsx';
import { Send, Square, Globe, Paperclip, Check, Loader2 } from 'lucide-react';
import { useChatStore } from '@/store/chatStore';
import { uploadDocument } from '@/lib/api';

interface Props {
  onSend: (text: string) => void;
  disabled?: boolean;
}

export default function ChatInput({ onSend, disabled }: Props) {
  const [text, setText] = useState('');
  const [uploadStatus, setUploadStatus] = useState<null | 'uploading' | 'done' | 'error'>(null);
  const [uploadMsg, setUploadMsg] = useState('');
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const { isStreaming, webSearchEnabled, setWebSearchEnabled } = useChatStore();

  const handleStop = () => {
    const store = useChatStore.getState();
    store.abortStream?.();
    store.setAbortStream(null);
    store.setIsStreaming(false);
    store.updateLastAssistantMessage({ isStreaming: false });
  };

  const handleSubmit = useCallback(() => {
    const trimmed = text.trim();
    if (!trimmed || disabled || isStreaming) return;
    onSend(trimmed);
    setText('');
    if (textareaRef.current) textareaRef.current.style.height = 'auto';
  }, [text, disabled, isStreaming, onSend]);

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const handleInput = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setText(e.target.value);
    const ta = e.target;
    ta.style.height = 'auto';
    ta.style.height = Math.min(ta.scrollHeight, 200) + 'px';
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadStatus('uploading');
    setUploadMsg(`Uploading ${file.name}…`);
    try {
      const res = await uploadDocument(file);
      setUploadStatus('done');
      setUploadMsg(`${res.filename} — ${res.chunks_ingested} chunks ingested`);
      setTimeout(() => { setUploadStatus(null); setUploadMsg(''); }, 4000);
    } catch (err) {
      setUploadStatus('error');
      setUploadMsg((err as Error).message);
      setTimeout(() => { setUploadStatus(null); setUploadMsg(''); }, 4000);
    }
    // Reset input so same file can be uploaded again
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  return (
    <div className="border-t border-border bg-background px-4 py-4">
      <div className="max-w-4xl mx-auto">
        {/* Toolbar row */}
        <div className="flex items-center gap-2 mb-2 px-1">
          {/* Web search toggle */}
          <button
            onClick={() => setWebSearchEnabled(!webSearchEnabled)}
            title={webSearchEnabled ? 'Web search ON — click to use knowledge base' : 'Using knowledge base — click to search the web'}
            className={clsx(
              'flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-medium transition-all border',
              webSearchEnabled
                ? 'bg-accent/15 text-accent border-accent/30 shadow-sm'
                : 'bg-surface-2 text-text-muted border-border hover:text-text-secondary hover:border-border/80',
            )}
          >
            <Globe size={13} />
            {webSearchEnabled ? 'Web Search' : 'Web Search'}
          </button>

          {/* Upload file */}
          <button
            onClick={() => fileInputRef.current?.click()}
            title="Upload a document (.txt, .md, .pdf, .csv, .json, .py, .js, .ts, .html)"
            className="flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-medium bg-surface-2 text-text-muted border border-border hover:text-text-secondary hover:border-border/80 transition-all"
          >
            <Paperclip size={13} />
            Upload
          </button>
          <input
            ref={fileInputRef}
            type="file"
            accept=".txt,.md,.csv,.json,.py,.js,.ts,.html,.pdf"
            onChange={handleFileUpload}
            className="hidden"
          />

          {/* Upload status */}
          {uploadStatus && (
            <span className={clsx(
              'flex items-center gap-1 text-[11px] ml-1',
              uploadStatus === 'uploading' && 'text-accent',
              uploadStatus === 'done' && 'text-success',
              uploadStatus === 'error' && 'text-error',
            )}>
              {uploadStatus === 'uploading' && <Loader2 size={11} className="animate-spin" />}
              {uploadStatus === 'done' && <Check size={11} />}
              {uploadMsg}
            </span>
          )}
        </div>

        {/* Input row */}
        <div
          className={clsx(
            'flex items-end gap-3 rounded-2xl border px-4 py-3 transition-colors',
            isStreaming
              ? 'border-accent/40 bg-surface'
              : 'border-border bg-surface hover:border-border/80 focus-within:border-accent/50',
          )}
        >
          <textarea
            ref={textareaRef}
            value={text}
            onChange={handleInput}
            onKeyDown={handleKeyDown}
            placeholder={
              webSearchEnabled
                ? 'Search the web — ask anything…'
                : 'Ask anything — research, code, analysis…'
            }
            rows={1}
            disabled={disabled}
            className={clsx(
              'flex-1 resize-none bg-transparent text-text-primary placeholder-text-muted',
              'text-sm leading-relaxed outline-none min-h-[24px] max-h-[200px]',
              'font-sans',
            )}
          />
          <button
            onClick={isStreaming ? handleStop : handleSubmit}
            disabled={!isStreaming && (!text.trim() || disabled)}
            className={clsx(
              'flex-shrink-0 w-9 h-9 rounded-xl flex items-center justify-center transition-all',
              isStreaming
                ? 'bg-error/20 hover:bg-error/30 text-error'
                : text.trim() && !disabled
                ? 'bg-accent hover:bg-accent-hover text-white shadow-md'
                : 'bg-surface-3 text-text-muted cursor-not-allowed',
            )}
          >
            {isStreaming ? <Square size={14} /> : <Send size={14} />}
          </button>
        </div>
        <p className="text-xs text-text-muted text-center mt-2">
          ARIA may make mistakes. Verify important information with cited sources.
        </p>
      </div>
    </div>
  );
}
