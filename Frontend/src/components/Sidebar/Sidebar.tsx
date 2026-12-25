import { useEffect, useRef, useState } from 'react';
import {
  Compass,
  Folder,
  Library,
  PanelLeft,
  Plug,
  Plus,
  Search,
  Sparkles,
  X,
} from 'lucide-react';
import type { ThemeMode } from '@/components/Common/ThemeToggle';
import { RecentChats } from '@/components/Sidebar/RecentChats';
import { SidebarItem } from '@/components/Sidebar/SidebarItem';
import { UserProfile } from '@/components/Sidebar/UserProfile';
import type { ChatSession } from '@/services/chatApi';

export type SidebarNavSection =
  | 'chat'
  | 'projects'
  | 'library'
  | 'explore'
  | 'plugins';

export interface SidebarProps {
  collapsed: boolean;
  mobileOpen: boolean;
  onToggleCollapsed: () => void;
  onCloseMobile: () => void;
  activeNav: SidebarNavSection;
  onSelectNav: (nav: SidebarNavSection) => void;
  sessions: ChatSession[];
  activeSessionId: string | null;
  onSelectSession: (sessionId: string) => void;
  onRenameSession: (sessionId: string, nextTitle: string) => void;
  onDeleteSession: (sessionId: string) => void;
  onClearChats: () => void;
  onNewChat: () => void;
  theme: ThemeMode;
  onToggleTheme: () => void;
}

/**
 * Collapsible desktop sidebar (~250px expanded / 60px collapsed) and mobile drawer.
 */
export function Sidebar({
  collapsed,
  mobileOpen,
  onToggleCollapsed,
  onCloseMobile,
  activeNav,
  onSelectNav,
  sessions,
  activeSessionId,
  onSelectSession,
  onRenameSession,
  onDeleteSession,
  onClearChats,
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
    return () => {
      window.removeEventListener('keydown', handleKeyDown);
    };
  }, [mobileOpen, onCloseMobile]);

  function handleSearchClick(isMobile: boolean) {
    if (!isMobile && collapsed) {
      onToggleCollapsed();
    }
    setSearchOpen((prev) => !prev);
    setTimeout(() => {
      searchInputRef.current?.focus();
    }, 0);
  }

  function renderSidebarBody(isMobile: boolean) {
    const isCollapsed = !isMobile && collapsed;

    return (
      <div className="flex h-full flex-col bg-[var(--bg-sidebar)] p-2.5">
        <div
          className={`mb-2 flex h-10 items-center ${
            isCollapsed ? 'justify-center' : 'justify-between px-1'
          }`}
        >
          {!isCollapsed && (
            <span className="flex items-center gap-2 text-sm font-semibold text-[var(--text-primary)]">
              <Sparkles
                className="h-4 w-4 text-[var(--accent)]"
                aria-hidden="true"
              />
              AI Assistant
            </span>
          )}
          {isMobile ? (
            <button
              type="button"
              onClick={onCloseMobile}
              aria-label="Close navigation drawer"
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
            >
              <X className="h-4 w-4" />
            </button>
          ) : (
            <button
              type="button"
              onClick={onToggleCollapsed}
              aria-label={isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              aria-expanded={!isCollapsed}
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
            >
              <PanelLeft className="h-4 w-4" />
            </button>
          )}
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
            label="Search"
            active={searchOpen}
            collapsed={isCollapsed}
            onClick={() => handleSearchClick(isMobile)}
          />

          {!isCollapsed && searchOpen && (
            <div className="px-0.5 py-1">
              <input
                ref={searchInputRef}
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Filter recents..."
                aria-label="Filter recent conversations"
                className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-main)] px-2.5 py-1.5 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-secondary)] focus:outline-none"
              />
            </div>
          )}

          <SidebarItem
            icon={Folder}
            label="Projects"
            active={activeNav === 'projects'}
            collapsed={isCollapsed}
            onClick={() => {
              onSelectNav('projects');
              if (isMobile) onCloseMobile();
            }}
          />
          <SidebarItem
            icon={Library}
            label="Your Library"
            active={activeNav === 'library'}
            collapsed={isCollapsed}
            onClick={() => {
              onSelectNav('library');
              if (isMobile) onCloseMobile();
            }}
          />
          <SidebarItem
            icon={Compass}
            label="Explore"
            badge="Beta"
            active={activeNav === 'explore'}
            collapsed={isCollapsed}
            onClick={() => {
              onSelectNav('explore');
              if (isMobile) onCloseMobile();
            }}
          />
          <SidebarItem
            icon={Plug}
            label="Plugins"
            active={activeNav === 'plugins'}
            collapsed={isCollapsed}
            onClick={() => {
              onSelectNav('plugins');
              if (isMobile) onCloseMobile();
            }}
          />
        </nav>

        {!isCollapsed ? (
          <RecentChats
            sessions={sessions}
            activeSessionId={activeSessionId}
            searchQuery={searchQuery}
            onSelectSession={(id) => {
              onSelectSession(id);
              if (isMobile) onCloseMobile();
            }}
            onRenameSession={onRenameSession}
            onDeleteSession={onDeleteSession}
          />
        ) : (
          <div className="flex-1" />
        )}

        <UserProfile
          collapsed={isCollapsed}
          theme={theme}
          onToggleTheme={onToggleTheme}
          onClearChats={onClearChats}
          hasSessions={sessions.length > 0}
        />
      </div>
    );
  }

  return (
    <>
      <aside
        aria-label="Sidebar"
        className={`hidden h-full shrink-0 border-r border-[var(--border-subtle)] transition-[width] duration-200 ease-out md:block ${
          collapsed ? 'w-[60px]' : 'w-[250px]'
        }`}
      >
        {renderSidebarBody(false)}
      </aside>

      {mobileOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Navigation drawer"
          className="fixed inset-0 z-50 flex md:hidden"
        >
          <aside className="h-full w-[260px] max-w-[85vw] border-r border-[var(--border-subtle)]">
            {renderSidebarBody(true)}
          </aside>
          <button
            type="button"
            aria-label="Dismiss navigation drawer"
            onClick={onCloseMobile}
            className="flex-1 bg-black/50"
          />
        </div>
      )}
    </>
  );
}
