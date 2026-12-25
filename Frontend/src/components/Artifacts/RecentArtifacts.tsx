import { FolderOpen, X } from 'lucide-react';
import { useState } from 'react';
import { ArtifactCard } from '@/components/Artifacts/ArtifactCard';
import AnimatedContent from '@/components/ReactBits/AnimatedContent';
import FadeContent from '@/components/ReactBits/FadeContent';
import type { ArtifactItem } from '@/services/chatApi';

export interface RecentArtifactsProps {
  artifacts: ArtifactItem[];
  onSelectArtifact: (artifact: ArtifactItem) => void;
}

/**
 * Horizontal "Recent artifacts" section below the composer toolbar with empty state.
 */
export function RecentArtifacts({
  artifacts,
  onSelectArtifact,
}: RecentArtifactsProps) {
  const [viewAllOpen, setViewAllOpen] = useState(false);

  return (
    <AnimatedContent
      trigger="mount"
      distance={10}
      delay={0.22}
      duration={0.38}
      className="mx-auto w-full max-w-[720px]"
    >
      <section aria-labelledby="recent-artifacts-heading">
      <div className="mb-3 flex items-center justify-between">
        <h2
          id="recent-artifacts-heading"
          className="text-xs font-medium text-[var(--text-secondary)] sm:text-[13px]"
        >
          Recent artifacts
        </h2>
        <button
          type="button"
          onClick={() => setViewAllOpen(true)}
          className="text-xs font-medium text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)]"
        >
          View all
        </button>
      </div>

      {artifacts.length === 0 ? (
        <div className="flex items-center gap-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] px-4 py-4">
          <span
            aria-hidden="true"
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] text-[var(--text-secondary)]"
          >
            <FolderOpen className="h-4 w-4" />
          </span>
          <div className="min-w-0">
            <p className="text-xs font-medium text-[var(--text-primary)] sm:text-[13px]">
              No artifacts yet
            </p>
            <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
              Files you attach or documents generated in your chats will appear here.
            </p>
          </div>
        </div>
      ) : (
        <div className="flex gap-3 overflow-x-auto pb-1 sm:grid sm:grid-cols-3 sm:overflow-visible">
          {artifacts.slice(0, 3).map((artifact) => (
            <ArtifactCard
              key={artifact.id}
              artifact={artifact}
              onSelect={onSelectArtifact}
            />
          ))}
        </div>
      )}

      {viewAllOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="All artifacts"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4"
        >
          <FadeContent
            trigger="mount"
            effect="fade"
            duration={0.22}
            className="w-full max-w-lg"
          >
            <div className="w-full rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-sidebar)] p-4 sm:p-5">
              <div className="mb-3 flex items-center justify-between">
                <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                  All artifacts
                </h3>
                <button
                  type="button"
                  onClick={() => setViewAllOpen(false)}
                  aria-label="Close artifacts dialog"
                  className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
              {artifacts.length === 0 ? (
                <p className="py-6 text-center text-xs text-[var(--text-secondary)]">
                  No artifacts available yet.
                </p>
              ) : (
                <div className="grid max-h-[60vh] grid-cols-1 gap-3 overflow-y-auto sm:grid-cols-2">
                  {artifacts.map((artifact) => (
                    <ArtifactCard
                      key={artifact.id}
                      artifact={artifact}
                      onSelect={(item) => {
                        setViewAllOpen(false);
                        onSelectArtifact(item);
                      }}
                    />
                  ))}
                </div>
              )}
            </div>
          </FadeContent>
        </div>
      )}
      </section>
    </AnimatedContent>
  );
}
