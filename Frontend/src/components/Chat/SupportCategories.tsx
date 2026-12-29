import {
  AppWindow,
  Cpu,
  Monitor,
  Wifi,
  type LucideIcon,
} from 'lucide-react';
import type { ThemeMode } from '@/components/Common/ThemeToggle';
import AnimatedContent from '@/components/ReactBits/AnimatedContent';
import SpotlightCard from '@/components/ReactBits/SpotlightCard';

interface SupportCategory {
  id: string;
  title: string;
  description: string;
  prompt: string;
  icon: LucideIcon;
}

const SUPPORT_CATEGORIES: SupportCategory[] = [
  {
    id: 'windows',
    title: 'Windows Support',
    description: 'Updates, crashes, performance, and sign-in issues',
    prompt: 'I need help troubleshooting a Windows issue: ',
    icon: Monitor,
  },
  {
    id: 'network',
    title: 'Network & Wi-Fi',
    description: 'VPN errors, DNS, slow speeds, and connection drops',
    prompt: 'I need help with a Network or Wi-Fi problem: ',
    icon: Wifi,
  },
  {
    id: 'hardware',
    title: 'Hardware Support',
    description: 'Battery, display, audio, docks, and peripherals',
    prompt: 'I need help diagnosing a hardware issue: ',
    icon: Cpu,
  },
  {
    id: 'software',
    title: 'Software Support',
    description: 'Installs, licensing, app crashes, and browser errors',
    prompt: 'I need help resolving a software issue: ',
    icon: AppWindow,
  },
];

export interface SupportCategoriesProps {
  theme: ThemeMode;
  onSelectCategory: (prompt: string) => void;
}

/**
 * Staggered 2x2 grid of IT support SpotlightCards with restrained blue cursor glow.
 */
export function SupportCategories({
  theme,
  onSelectCategory,
}: SupportCategoriesProps) {
  const spotlightHex = theme === 'dark' ? '#3b82f6' : '#2563eb';

  return (
    <section
      aria-label="IT support categories"
      className="mx-auto w-full max-w-[720px]"
    >
      <AnimatedContent
        trigger="mount"
        distance={14}
        delay={0.14}
        stagger={0.06}
        duration={0.4}
        className="grid w-full auto-rows-fr grid-cols-1 gap-3 min-[420px]:grid-cols-2"
      >
        {SUPPORT_CATEGORIES.map((category) => {
          const Icon = category.icon;
          return (
            <SpotlightCard
              key={category.id}
              theme={theme}
              spotlightColor={spotlightHex}
              intensity={theme === 'dark' ? 0.14 : 0.1}
              borderGlow={theme === 'dark' ? 0.45 : 0.3}
              spotlightSize={210}
              softness={0.82}
              proximity={48}
              flare={false}
              className="h-full rounded-2xl p-0 transition-transform duration-150 hover:-translate-y-0.5"
              style={
                {
                  '--spotlight-card-surface': 'var(--bg-card)',
                  '--spotlight-card-border': 'var(--border-subtle)',
                  '--spotlight-card-shadow': 'none',
                } as React.CSSProperties
              }
            >
              <button
                type="button"
                onClick={() => onSelectCategory(category.prompt)}
                className="flex h-full w-full items-start gap-3 rounded-2xl p-4 text-left transition-colors focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-[var(--accent)]"
              >
                <span
                  aria-hidden="true"
                  className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-secondary)] text-[var(--accent)]"
                >
                  <Icon className="h-4 w-4" />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block text-[14px] font-medium leading-5 text-[var(--text-primary)]">
                    {category.title}
                  </span>
                  <span className="mt-1 block text-xs leading-5 text-[var(--text-secondary)]">
                    {category.description}
                  </span>
                </span>
              </button>
            </SpotlightCard>
          );
        })}
      </AnimatedContent>
    </section>
  );
}
