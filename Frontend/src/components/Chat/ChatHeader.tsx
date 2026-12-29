import { Menu, Moon, Plus, Sun } from 'lucide-react';
import { IconButton } from '@/components/Common/IconButton';
import type { ThemeMode } from '@/components/Common/ThemeToggle';

export interface ChatHeaderProps {
  title: string;
  onOpenMobileMenu: () => void;
  onNewChat: () => void;
  theme: ThemeMode;
  onToggleTheme: () => void;
}

/**
 * Top bar providing mobile drawer access, active context title, and theme toggle.
 */
export function ChatHeader({
  title,
  onOpenMobileMenu,
  onNewChat,
  theme,
  onToggleTheme,
}: ChatHeaderProps) {
  return (
    <header className="flex h-12 w-full shrink-0 items-center justify-between border-b border-[var(--border-subtle)] bg-[var(--bg-main)] px-4 sm:h-14 sm:px-6 md:border-b-0">
      <div className="flex min-w-0 items-center gap-2">
        <IconButton
          label="Open navigation menu"
          onClick={onOpenMobileMenu}
          className="md:hidden"
        >
          <Menu className="h-5 w-5" />
        </IconButton>
        <span className="truncate text-sm font-medium text-[var(--text-primary)] md:hidden">
          {title}
        </span>
      </div>

      <div className="hidden items-center gap-2 rounded-full border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-3 py-1 text-xs text-[var(--text-secondary)] md:inline-flex">
        <span>AI Assistant</span>
        <span aria-hidden="true">·</span>
        <span className="text-[var(--text-primary)]">IT Support</span>
      </div>

      <div className="flex items-center gap-1">
        <IconButton
          label={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
          onClick={onToggleTheme}
        >
          {theme === 'dark' ? (
            <Sun className="h-4 w-4" />
          ) : (
            <Moon className="h-4 w-4" />
          )}
        </IconButton>
        <IconButton
          label="Start new chat"
          onClick={onNewChat}
          className="md:hidden"
        >
          <Plus className="h-5 w-5" />
        </IconButton>
      </div>
    </header>
  );
}
