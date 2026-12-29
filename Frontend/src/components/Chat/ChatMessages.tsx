import { useEffect, useRef } from 'react';
import { MessageBubble } from '@/components/Chat/MessageBubble';
import FadeContent from '@/components/ReactBits/FadeContent';
import type { ChatMessage } from '@/services/chatApi';

export interface ChatMessagesProps {
  messages: ChatMessage[];
  apiNotice: string | null;
  onRegenerateLast: () => void;
  isGenerating: boolean;
}

/**
 * Centered conversation transcript with FadeContent message reveals and loading state.
 */
export function ChatMessages({
  messages,
  apiNotice,
  onRegenerateLast,
  isGenerating,
}: ChatMessagesProps) {
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [messages.length, apiNotice, isGenerating]);

  return (
    <div
      aria-label="Conversation messages"
      className="mx-auto flex w-full max-w-[720px] flex-col gap-6 py-2"
    >
      {messages.map((message, index) => {
        const isLast = index === messages.length - 1;
        return (
          <MessageBubble
            key={message.id}
            message={message}
            isGenerating={isGenerating}
            onRegenerate={isLast ? onRegenerateLast : undefined}
          />
        );
      })}

      {isGenerating && (
        <FadeContent trigger="mount" effect="fade" duration={0.22}>
          <div
            role="status"
            aria-live="polite"
            className="inline-flex items-center gap-2 text-sm text-[var(--text-secondary)]"
          >
            <span aria-hidden="true" className="inline-flex items-center gap-1">
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-[var(--accent)]" />
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-[var(--accent)] [animation-delay:150ms]" />
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-[var(--accent)] [animation-delay:300ms]" />
            </span>
            <span>Checking your request...</span>
          </div>
        </FadeContent>
      )}

      {!isGenerating && apiNotice && (
        <FadeContent trigger="mount" effect="fade" duration={0.3}>
          <div
            role="status"
            className="text-[14px] leading-6 text-[var(--text-secondary)]"
          >
            {apiNotice}
          </div>
        </FadeContent>
      )}

      <div ref={bottomRef} />
    </div>
  );
}
