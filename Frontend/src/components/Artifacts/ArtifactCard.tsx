import { Code2, FileText, Paperclip } from 'lucide-react';
import type { ArtifactItem } from '@/services/chatApi';

export interface ArtifactCardProps {
  artifact: ArtifactItem;
  onSelect: (artifact: ArtifactItem) => void;
}

/**
 * Clickable artifact preview card displaying thumbnail snippet, title, and date.
 */
export function ArtifactCard({ artifact, onSelect }: ArtifactCardProps) {
  const Icon =
    artifact.kind === 'code'
      ? Code2
      : artifact.kind === 'attachment'
        ? Paperclip
        : FileText;

  return (
    <button
      type="button"
      onClick={() => onSelect(artifact)}
      className="group flex w-[220px] shrink-0 flex-col overflow-hidden rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] text-left transition-colors hover:border-[var(--text-secondary)] sm:w-full"
    >
      <div className="flex h-24 w-full flex-col justify-between border-b border-[var(--border-subtle)] bg-[var(--bg-secondary)] p-3">
        <div className="flex items-center justify-between">
          <span className="inline-flex h-6 w-6 items-center justify-center rounded-md bg-[var(--bg-main)] text-[var(--accent)]">
            <Icon className="h-3.5 w-3.5" aria-hidden="true" />
          </span>
          <span className="text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
            {artifact.kind}
          </span>
        </div>
        <p className="line-clamp-2 font-mono text-[11px] leading-4 text-[var(--text-secondary)]">
          {artifact.preview}
        </p>
      </div>

      <div className="flex items-center justify-between gap-2 px-3 py-2.5">
        <span className="min-w-0 truncate text-xs font-medium text-[var(--text-primary)]">
          {artifact.title}
        </span>
        <span className="shrink-0 text-[11px] text-[var(--text-secondary)]">
          {artifact.updatedAt}
        </span>
      </div>
    </button>
  );
}
