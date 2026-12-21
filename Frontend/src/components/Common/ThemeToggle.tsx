import { Moon, Sun } from 'lucide-react';

export type ThemeMode = 'dark' | 'light';

export interface ThemeToggleProps {
  theme: ThemeMode;
  onToggle: () => void;
}

/**
 * Accessible dark/light theme switcher control for account settings.
 */
export function ThemeToggle({ theme, onToggle }: ThemeToggleProps) {
  const isDark = theme === 'dark';

  return (
    <button
      type="button"
      role="switch"
      aria-checked={isDark}
      aria-label="Toggle color theme"
      onClick={onToggle}
      className="flex min-h-[38px] w-full items-center justify-between gap-3 rounded-lg px-2.5 py-1.5 text-left text-xs font-medium text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-hover)] sm:text-[13px]"
    >
      <span className="flex items-center gap-2">
        {isDark ? (
          <Moon className="h-4 w-4 text-[var(--text-secondary)]" aria-hidden="true" />
        ) : (
          <Sun className="h-4 w-4 text-[var(--accent)]" aria-hidden="true" />
        )}
        <span>{isDark ? 'Dark theme' : 'Light theme'}</span>
      </span>
      <span className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-2 py-0.5 text-[11px] text-[var(--text-secondary)]">
        Switch
      </span>
    </button>
  );
}
