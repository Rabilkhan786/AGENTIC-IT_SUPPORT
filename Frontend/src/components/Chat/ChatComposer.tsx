import { useEffect, useRef } from 'react';
import { ArrowUp, Square } from 'lucide-react';

export interface ChatComposerProps {
  value: string;
  onChange: (value: string) => void;
  onSend: () => void;
  onStop: () => void;
  isGenerating: boolean;
  focusTrigger?: number;
}

const MAX_TEXTAREA_HEIGHT_PX = 180;

/** Collect and submit one employee message to the backend conversation API. */
export function ChatComposer({
  value,
  onChange,
  onSend,
  onStop,
  isGenerating,
  focusTrigger = 0,
}: ChatComposerProps) {
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const canSend = !isGenerating && value.trim().length > 0;

  useEffect(() => {
    const element = textareaRef.current;
    if (!element) {
      return;
    }
    element.style.height = 'auto';
    element.style.height = `${Math.min(element.scrollHeight, MAX_TEXTAREA_HEIGHT_PX)}px`;
  }, [value]);

  useEffect(() => {
    if (focusTrigger > 0) {
      textareaRef.current?.focus();
    }
  }, [focusTrigger]);

  function handleKeyDown(event: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (
      event.key === 'Enter' &&
      !event.shiftKey &&
      !event.nativeEvent.isComposing
    ) {
      event.preventDefault();
      if (canSend) {
        onSend();
      }
    }
  }

  return (
    <div className="relative mx-auto w-full max-w-[720px]">
      <div
        data-testid="chat-composer"
        className="flex flex-col gap-3 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-composer)] p-3.5 transition-colors focus-within:border-[var(--text-secondary)] sm:p-4"
      >
        <textarea
          ref={textareaRef}
          rows={1}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="How can I help you today?"
          aria-label="How can I help you today?"
          disabled={isGenerating}
          className="block max-h-[180px] min-h-[28px] w-full resize-none border-0 bg-transparent p-0 text-[15px] leading-6 text-[var(--text-primary)] placeholder:text-[var(--text-secondary)] focus:outline-none"
        />
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs text-[var(--text-secondary)]">IT Support</span>
          {isGenerating ? (
            <button
              type="button"
              onClick={onStop}
              aria-label="Stop generation"
              className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[var(--text-primary)] text-[var(--bg-main)] transition-colors"
            >
              <Square className="h-3.5 w-3.5 fill-current" />
            </button>
          ) : (
            <button
              type="button"
              onClick={onSend}
              disabled={!canSend}
              aria-label="Send message"
              className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[var(--accent)] text-white transition-colors hover:bg-[var(--accent-hover)] disabled:cursor-not-allowed disabled:bg-[var(--bg-secondary)] disabled:text-[var(--text-secondary)]"
            >
              <ArrowUp className="h-4 w-4" strokeWidth={2.25} />
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
