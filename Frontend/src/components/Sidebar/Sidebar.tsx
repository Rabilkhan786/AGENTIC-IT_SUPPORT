import { useEffect, useRef, useState } from 'react';
import { PanelLeft, Plus, Search, Sparkles, X } from 'lucide-react';
import type { ThemeMode } from '@/components/Common/ThemeToggle';
import { RecentChats } from '@/components/Sidebar/RecentChats';
import { SidebarItem } from '@/components/Sidebar/SidebarItem';
import { UserProfile } from '@/components/Sidebar/UserProfile';
import type { ChatSession } from '@/services/chatApi';

export type SidebarNavSection = 'chat';

export interface SidebarProps {
  collapsed: boolean;
  mobileOpen: boolean;
  onToggleCollapsed: () => void;
  onCloseMobile: () => void;
  sessions: ChatSession[];
  activeSessionId: string | null;
  onSelectSession: (sessionId: string) => void;
  onNewChat: () => void;
  theme: ThemeMode;
  onToggleTheme: () => void;
}

/** Show only navigation backed by the conversation API. */
export function Sidebar({
  collapsed,
  mobileOpen,
  onToggleCollapsed,
  onCloseMobile,
  sessions,
  activeSessionId,
  onSelectSession,
  onNewChat,
  theme,
  onToggleTheme,
}: SidebarProps) {
  const [searchOpen, setSearchOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const searchInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (!mobileOpen) {
      return;
    }
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        onCloseMobile();
      }
    }
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [mobileOpen, onCloseMobile]);

  function handleSearchClick(isMobile: boolean) {
    if (!isMobile && collapsed) {
      onToggleCollapsed();
    }
    setSearchOpen((previous) => !previous);
    setTimeout(() => searchInputRef.current?.focus(), 0);
  }

  function renderSidebarBody(isMobile: boolean) {
    const isCollapsed = !isMobile && collapsed;
    return (
      <div className="flex h-full flex-col bg-[var(--bg-sidebar)] p-2.5">
        <div
          className={`mb-2 flex h-10 items-center ${isCollapsed ? 'justify-center' : 'justify-between px-1'}`}
        >
          {!isCollapsed && (
            <span className="flex items-center gap-2 text-sm font-semibold text-[var(--text-primary)]">
              <Sparkles className="h-4 w-4 text-[var(--accent)]" aria-hidden="true" />
              AI Assistant
            </span>
          )}
          <button
            type="button"
            onClick={isMobile ? onCloseMobile : onToggleCollapsed}
            aria-label={isMobile ? 'Close navigation drawer' : isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            aria-expanded={isMobile ? undefined : !isCollapsed}
            className="inline-flex h-9 w-9 items-center justify-center rounded-lg text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
          >
            {isMobile ? <X className="h-4 w-4" /> : <PanelLeft className="h-4 w-4" />}
          </button>
        </div>

        <nav aria-label="Primary sidebar navigation" className="space-y-1">
          <SidebarItem
            icon={Plus}
            label="New Chat"
            prominent
            collapsed={isCollapsed}
            onClick={() => {
              onNewChat();
              if (isMobile) onCloseMobile();
            }}
          />
          <SidebarItem
            icon={Search}
            label="Search conversations"
            active={searchOpen}
            collapsed={isCollapsed}
            onClick={() => handleSearchClick(isMobile)}
          />
        </nav>

        {!isCollapsed && searchOpen && (
          <input
            ref={searchInputRef}
            value={searchQuery}
            onChange={(event) => setSearchQuery(event.target.value)}
            placeholder="Search conversations..."
            aria-label="Search conversations"
            className="mt-1 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-main)] px-2.5 py-2 text-xs text-[var(--text-primary)] outline-none placeholder:text-[var(--text-secondary)]"
          />
        )}

        {!isCollapsed ? (
          <RecentChats
            sessions={sessions}
            activeSessionId={activeSessionId}
            searchQuery={searchQuery}
            onSelectSession={(id) => {
              onSelectSession(id);
              if (isMobile) onCloseMobile();
            }}
          />
        ) : (
          <div className="flex-1" />
        )}

        <UserProfile
          collapsed={isCollapsed}
          theme={theme}
          onToggleTheme={onToggleTheme}
        />
      </div>
    );
  }

  return (
    <>
      <aside
        aria-label="Sidebar"
        className={`hidden h-full shrink-0 border-r border-[var(--border-subtle)] transition-[width] duration-200 ease-out md:block ${collapsed ? 'w-[60px]' : 'w-[250px]'}`}
      >
        {renderSidebarBody(false)}
      </aside>
      {mobileOpen && (
        <div role="dialog" aria-modal="true" aria-label="Navigation drawer" className="fixed inset-0 z-50 flex md:hidden">
          <aside className="h-full w-[260px] max-w-[85vw] border-r border-[var(--border-subtle)]">
            {renderSidebarBody(true)}
          </aside>
          <button type="button" aria-label="Dismiss navigation drawer" onClick={onCloseMobile} className="flex-1 bg-black/50" />
        </div>
      )}
    </>
  );
}
