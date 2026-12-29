import type { ChatSession } from '@/services/chatApi';

export interface RecentChatsProps {
  sessions: ChatSession[];
  activeSessionId: string | null;
  searchQuery: string;
  onSelectSession: (sessionId: string) => void;
}

/**
 * Render the employee-owned conversations returned by the backend.
 */
export function RecentChats({
  sessions,
  activeSessionId,
  searchQuery,
  onSelectSession,
}: RecentChatsProps) {
  const normalizedQuery = searchQuery.trim().toLowerCase();
  const filteredSessions = normalizedQuery
    ? sessions.filter((s) => s.title.toLowerCase().includes(normalizedQuery))
    : sessions;

  return (
    <div className="flex min-h-0 flex-1 flex-col pt-3">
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
            {filteredSessions.map((session) => (
              <li key={session.id}>
                <button
                  type="button"
                  onClick={() => onSelectSession(session.id)}
                  className={`min-h-[34px] w-full truncate rounded-lg px-2.5 py-1.5 text-left text-[13px] transition-colors ${
                    session.id === activeSessionId
                      ? 'bg-[var(--bg-secondary)] text-[var(--text-primary)]'
                      : 'text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]'
                  }`}
                >
                  {session.title}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
