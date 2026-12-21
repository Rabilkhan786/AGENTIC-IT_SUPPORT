import { Sparkles } from 'lucide-react';

/**
 * Centered minimalist welcome greeting inspired by desktop AI assistants.
 */
export function WelcomeScreen() {
  return (
    <section
      aria-labelledby="welcome-heading"
      className="flex w-full flex-col items-center text-center"
    >
      <div className="flex flex-wrap items-center justify-center gap-2.5 sm:gap-3">
        <span
          aria-hidden="true"
          className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-[var(--accent)]"
        >
          <Sparkles className="h-6 w-6" />
        </span>
        <h1
          id="welcome-heading"
          className="text-[clamp(1.375rem,3vw,2rem)] font-medium leading-tight tracking-tight text-[var(--text-primary)]"
        >
          Hello! How can I help you today?
        </h1>
      </div>
    </section>
  );
}
