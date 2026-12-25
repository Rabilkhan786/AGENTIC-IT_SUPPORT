import { Sparkles } from 'lucide-react';
import AnimatedContent from '@/components/ReactBits/AnimatedContent';
import BlurText from '@/components/ReactBits/BlurText';

/**
 * Centered welcome screen powered by React Bits BlurText and AnimatedContent.
 */
export function WelcomeScreen() {
  return (
    <section
      aria-labelledby="welcome-heading"
      className="flex w-full flex-col items-center text-center"
    >
      <div className="flex flex-wrap items-center justify-center gap-2.5 sm:gap-3">
        <AnimatedContent
          trigger="mount"
          distance={10}
          scale={0.92}
          duration={0.38}
          className="inline-flex shrink-0"
        >
          <span
            aria-hidden="true"
            className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-secondary)] text-[var(--accent)]"
          >
            <Sparkles className="h-5 w-5" />
          </span>
        </AnimatedContent>

        <BlurText
          as="h1"
          id="welcome-heading"
          text="Hello! How can I help you today?"
          animateBy="words"
          direction="bottom"
          delay={55}
          stepDuration={0.26}
          blur={6}
          distance={10}
          trigger="load"
          className="justify-center text-center text-[clamp(1.375rem,3vw,2rem)] font-medium leading-tight tracking-tight text-[var(--text-primary)]"
        />
      </div>

      <AnimatedContent
        trigger="mount"
        distance={8}
        delay={0.18}
        duration={0.38}
      >
        <p className="mt-2.5 text-sm leading-6 text-[var(--text-secondary)]">
          Select an IT support category below or describe the issue you&apos;re experiencing.
        </p>
      </AnimatedContent>
    </section>
  );
}
