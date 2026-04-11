'use client';

import React from 'react';
import { clsx } from 'clsx';
import { MessageSquare, BookOpen, Cpu, ChevronLeft, ChevronRight, Plus } from 'lucide-react';
import { useChatStore } from '@/store/chatStore';

const navItems = [
  { id: 'chat', label: 'Chat', icon: MessageSquare },
  { id: 'research', label: 'Research', icon: BookOpen },
  { id: 'agents', label: 'Agents', icon: Cpu },
];

export default function Sidebar() {
  const { sidebarOpen, setSidebarOpen, messages, resetChat } = useChatStore();

  return (
    <aside
      className={clsx(
        'flex flex-col h-full bg-surface border-r border-border transition-all duration-300',
        sidebarOpen ? 'w-64' : 'w-14',
      )}
    >
      {/* Header */}
      <div className="flex items-center justify-between px-3 py-4 border-b border-border">
        {sidebarOpen && (
          <div className="flex items-center gap-2">
            <div className="w-7 h-7 rounded-lg bg-accent flex items-center justify-center text-white font-bold text-sm">
              R
            </div>
            <span className="font-semibold text-text-primary text-sm tracking-wide">RA 1</span>
          </div>
        )}
        <button
          onClick={() => setSidebarOpen(!sidebarOpen)}
          className="p-1.5 rounded-md hover:bg-surface-3 text-text-secondary hover:text-text-primary transition-colors ml-auto"
        >
          {sidebarOpen ? <ChevronLeft size={16} /> : <ChevronRight size={16} />}
        </button>
      </div>

      {/* New chat */}
      <div className="px-2 py-3">
        <button
          className={clsx(
            'flex items-center gap-2 w-full px-3 py-2 rounded-lg text-sm',
            'bg-accent/10 hover:bg-accent/20 text-accent border border-accent/20',
            'transition-colors font-medium',
          )}
          onClick={() => resetChat()}
        >
          <Plus size={15} />
          {sidebarOpen && <span>New Chat</span>}
        </button>
      </div>

      {/* Nav */}
      <nav className="flex-1 px-2 space-y-1">
        {navItems.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            className={clsx(
              'flex items-center gap-3 w-full px-3 py-2 rounded-lg text-sm transition-colors',
              'text-text-secondary hover:text-text-primary hover:bg-surface-3',
            )}
          >
            <Icon size={16} className="flex-shrink-0" />
            {sidebarOpen && <span>{label}</span>}
          </button>
        ))}
      </nav>

      {/* Recent sessions */}
      {sidebarOpen && messages.length > 0 && (
        <div className="px-2 py-3 border-t border-border">
          <p className="text-xs text-text-muted px-2 mb-2 font-medium uppercase tracking-wider">
            Recent
          </p>
          <div className="text-xs text-text-secondary px-3 py-2 rounded-lg hover:bg-surface-3 cursor-pointer truncate">
            {messages.find((m) => m.role === 'user')?.content.slice(0, 40) ?? 'Current session'}...
          </div>
        </div>
      )}

      {/* Footer */}
      <div className="px-3 py-3 border-t border-border">
        {sidebarOpen && (
          <p className="text-xs text-text-muted text-center">
            RA 1 v1.0 · Research Assistant One
          </p>
        )}
      </div>
    </aside>
  );
}
