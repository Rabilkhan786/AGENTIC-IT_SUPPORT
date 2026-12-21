import { useEffect, useRef, useState } from 'react';
import { ChevronsUpDown, Trash2 } from 'lucide-react';
import { ThemeToggle, type ThemeMode } from '@/components/Common/ThemeToggle';

export interface UserProfileProps {
  collapsed?: boolean;
  theme: ThemeMode;
  onToggleTheme: () => void;
  onClearChats: () => void;
  hasSessions: boolean;
}

/**
 * Bottom sidebar account summary with theme settings and workspace actions.
 */
export function UserProfile({
  collapsed = false,
  theme,
  onToggleTheme,
  onClearChats,
  hasSessions,
}: UserProfileProps) {
  const [menuOpen, setMenuOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!menuOpen) {
      return;
    }
    function handleOutsideClick(event: MouseEvent) {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) {
        setMenuOpen(false);
      }
    }
    function handleEscape(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        setMenuOpen(false);
      }
    }
    document.addEventListener('mousedown', handleOutsideClick);
    window.addEventListener('keydown', handleEscape);
    return () => {
      document.removeEventListener('mousedown', handleOutsideClick);
      window.removeEventListener('keydown', handleEscape);
    };
  }, [menuOpen]);

  return (
    <div
      ref={rootRef}
      className="relative shrink-0 border-t border-[var(--border-subtle)] pt-2"
    >
      {menuOpen && (
        <div
          role="dialog"
          aria-label="Account and settings menu"
          className="absolute bottom-full left-0 z-50 mb-2 w-56 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-main)] p-1.5"
        >
          <div className="px-2.5 py-1.5 text-[11px] font-medium text-[var(--text-secondary)]">
            Settings
          </div>
          <ThemeToggle theme={theme} onToggle={onToggleTheme} />
          <button
            type="button"
            disabled={!hasSessions}
            onClick={() => {
              onClearChats();
              setMenuOpen(false);
            }}
            className="mt-1 flex min-h-[38px] w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs font-medium text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)] disabled:cursor-not-allowed disabled:opacity-40 sm:text-[13px]"
          >
            <Trash2 className="h-4 w-4" aria-hidden="true" />
            Clear recent chats
          </button>
        </div>
      )}

      <button
        type="button"
        onClick={() => setMenuOpen((prev) => !prev)}
        aria-label="Open account menu"
        aria-expanded={menuOpen}
        className={`flex min-h-[44px] w-full items-center rounded-lg px-2 py-1.5 text-left transition-colors hover:bg-[var(--bg-hover)] ${
          collapsed ? 'justify-center' : 'justify-between gap-2.5'
        }`}
      >
        <span className="flex min-w-0 items-center gap-2.5">
          <span
            aria-hidden="true"
            className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[var(--accent)] text-xs font-semibold text-white"
          >
            A
          </span>
          {!collapsed && (
            <span className="min-w-0 leading-tight">
              <span className="block truncate text-[13px] font-medium text-[var(--text-primary)]">
                Workspace User
              </span>
              <span className="block truncate text-[11px] text-[var(--text-secondary)]">
                Standard plan
              </span>
            </span>
          )}
        </span>
        {!collapsed && (
          <ChevronsUpDown
            className="h-4 w-4 shrink-0 text-[var(--text-secondary)]"
            aria-hidden="true"
          />
        )}
      </button>
    </div>
  );
}
