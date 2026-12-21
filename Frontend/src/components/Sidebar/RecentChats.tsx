import { useEffect, useRef, useState } from 'react';
import { Check, MoreHorizontal, Pencil, Trash2, X } from 'lucide-react';
import type { ChatSession } from '@/services/chatApi';

export interface RecentChatsProps {
  sessions: ChatSession[];
  activeSessionId: string | null;
  searchQuery: string;
  onSelectSession: (sessionId: string) => void;
  onRenameSession: (sessionId: string, nextTitle: string) => void;
  onDeleteSession: (sessionId: string) => void;
}

/**
 * Scrollable "Recents" conversation list with selection, inline rename, and delete actions.
 */
export function RecentChats({
  sessions,
  activeSessionId,
  searchQuery,
  onSelectSession,
  onRenameSession,
  onDeleteSession,
}: RecentChatsProps) {
  const [menuSessionId, setMenuSessionId] = useState<string | null>(null);
  const [editingSessionId, setEditingSessionId] = useState<string | null>(null);
  const [draftTitle, setDraftTitle] = useState('');
  const menuContainerRef = useRef<HTMLDivElement | null>(null);

  const normalizedQuery = searchQuery.trim().toLowerCase();
  const filteredSessions = normalizedQuery
    ? sessions.filter((s) => s.title.toLowerCase().includes(normalizedQuery))
    : sessions;

  useEffect(() => {
    if (!menuSessionId) {
      return;
    }
    function handleOutsideClick(event: MouseEvent) {
      if (
        menuContainerRef.current &&
        !menuContainerRef.current.contains(event.target as Node)
      ) {
        setMenuSessionId(null);
      }
    }
    document.addEventListener('mousedown', handleOutsideClick);
    return () => {
      document.removeEventListener('mousedown', handleOutsideClick);
    };
  }, [menuSessionId]);

  function startEditing(session: ChatSession) {
    setMenuSessionId(null);
    setEditingSessionId(session.id);
    setDraftTitle(session.title);
  }

  function commitRename(sessionId: string) {
    const trimmed = draftTitle.trim();
    if (trimmed) {
      onRenameSession(sessionId, trimmed);
    }
    setEditingSessionId(null);
  }

  return (
    <div ref={menuContainerRef} className="flex min-h-0 flex-1 flex-col pt-3">
      <div className="px-2.5 pb-1.5">
        <span className="text-[11px] font-medium tracking-wide text-[var(--text-secondary)]">
          Recents
        </span>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto pr-1">
        {filteredSessions.length === 0 ? (
          <p className="px-2.5 py-2 text-xs text-[var(--text-secondary)]">
            {normalizedQuery
              ? 'No matching conversations.'
              : 'No recent chats yet.'}
          </p>
        ) : (
          <ul aria-label="Recent conversations" className="space-y-0.5">
            {filteredSessions.map((session) => {
              const isSelected = session.id === activeSessionId;
              const isEditing = session.id === editingSessionId;
              const isMenuOpen = session.id === menuSessionId;

              if (isEditing) {
                return (
                  <li
                    key={session.id}
                    className="flex items-center gap-1 rounded-lg bg-[var(--bg-secondary)] px-2 py-1"
                  >
                    <input
                      type="text"
                      value={draftTitle}
                      onChange={(e) => setDraftTitle(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') {
                          commitRename(session.id);
                        } else if (e.key === 'Escape') {
                          setEditingSessionId(null);
                        }
                      }}
                      aria-label="Rename conversation"
                      autoFocus
                      className="min-w-0 flex-1 rounded bg-[var(--bg-main)] px-2 py-1 text-xs text-[var(--text-primary)] focus:outline-none"
                    />
                    <button
                      type="button"
                      onClick={() => commitRename(session.id)}
                      aria-label="Save title"
                      className="inline-flex h-6 w-6 items-center justify-center rounded text-[var(--text-primary)] hover:bg-[var(--bg-hover)]"
                    >
                      <Check className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => setEditingSessionId(null)}
                      aria-label="Cancel rename"
                      className="inline-flex h-6 w-6 items-center justify-center rounded text-[var(--text-secondary)] hover:bg-[var(--bg-hover)]"
                    >
                      <X className="h-3.5 w-3.5" />
                    </button>
                  </li>
                );
              }

              return (
                <li key={session.id} className="group relative">
                  <div
                    className={`flex items-center rounded-lg transition-colors ${
                      isSelected
                        ? 'bg-[var(--bg-secondary)] text-[var(--text-primary)]'
                        : 'text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]'
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => onSelectSession(session.id)}
                      className="min-h-[34px] min-w-0 flex-1 truncate px-2.5 py-1.5 text-left text-[13px]"
                    >
                      {session.title}
                    </button>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setMenuSessionId(isMenuOpen ? null : session.id);
                      }}
                      aria-label={`Options for ${session.title}`}
                      aria-expanded={isMenuOpen}
                      className={`mr-1 inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-md text-[var(--text-secondary)] transition-opacity hover:bg-[var(--bg-main)] hover:text-[var(--text-primary)] ${
                        isMenuOpen || isSelected
                          ? 'opacity-100'
                          : 'opacity-100 md:opacity-0 md:group-hover:opacity-100 md:focus-visible:opacity-100'
                      }`}
                    >
                      <MoreHorizontal className="h-4 w-4" />
                    </button>
                  </div>

                  {isMenuOpen && (
                    <div
                      role="menu"
                      aria-label={`Actions for ${session.title}`}
                      className="absolute right-1 top-full z-40 mt-1 w-36 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-main)] p-1"
                    >
                      <button
                        type="button"
                        role="menuitem"
                        onClick={() => startEditing(session)}
                        className="flex min-h-[34px] w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs text-[var(--text-primary)] hover:bg-[var(--bg-hover)]"
                      >
                        <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                        Rename
                      </button>
                      <button
                        type="button"
                        role="menuitem"
                        onClick={() => {
                          setMenuSessionId(null);
                          onDeleteSession(session.id);
                        }}
                        className="flex min-h-[34px] w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs text-red-400 hover:bg-[var(--bg-hover)]"
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                        Delete
                      </button>
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </div>
  );
}
