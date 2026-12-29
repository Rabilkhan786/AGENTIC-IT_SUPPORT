import { useEffect, useRef, useState } from 'react';
import { ChevronsUpDown } from 'lucide-react';
import { ThemeToggle, type ThemeMode } from '@/components/Common/ThemeToggle';

export interface UserProfileProps {
  collapsed?: boolean;
  theme: ThemeMode;
  onToggleTheme: () => void;
}

/**
 * Bottom sidebar employee summary with the available theme setting.
 */
export function UserProfile({
  collapsed = false,
  theme,
  onToggleTheme,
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
                Employee
              </span>
              <span className="block truncate text-[11px] text-[var(--text-secondary)]">
                IT Support employee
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
