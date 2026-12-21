import type { LucideIcon } from 'lucide-react';

export interface SidebarItemProps {
  icon: LucideIcon;
  label: string;
  active?: boolean;
  prominent?: boolean;
  collapsed?: boolean;
  badge?: string;
  onClick: () => void;
}

/**
 * Reusable sidebar navigation row supporting expanded, collapsed, and prominent styles.
 */
export function SidebarItem({
  icon: Icon,
  label,
  active = false,
  prominent = false,
  collapsed = false,
  badge,
  onClick,
}: SidebarItemProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      title={collapsed ? label : undefined}
      aria-current={active ? 'page' : undefined}
      className={`flex min-h-[38px] w-full items-center rounded-lg px-2.5 py-2 text-[13px] font-medium transition-colors ${
        collapsed ? 'justify-center px-0' : 'justify-between gap-2.5'
      } ${
        prominent
          ? 'border border-[var(--border-subtle)] bg-[var(--bg-secondary)] text-[var(--text-primary)] hover:bg-[var(--bg-hover)]'
          : active
            ? 'bg-[var(--bg-secondary)] text-[var(--text-primary)]'
            : 'text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]'
      }`}
    >
      <span className="flex min-w-0 items-center gap-2.5">
        <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
        {!collapsed && <span className="truncate">{label}</span>}
      </span>
      {!collapsed && badge && (
        <span className="shrink-0 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-main)] px-1.5 py-0.5 text-[10px] font-medium text-[var(--text-secondary)]">
          {badge}
        </span>
      )}
    </button>
  );
}
