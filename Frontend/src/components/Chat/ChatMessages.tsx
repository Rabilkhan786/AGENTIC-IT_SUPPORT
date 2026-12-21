import { useEffect, useRef } from 'react';
import { MessageBubble } from '@/components/Chat/MessageBubble';
import type { ChatMessage } from '@/services/chatApi';

export interface ChatMessagesProps {
  messages: ChatMessage[];
  apiNotice: string | null;
  onRegenerateLast: () => void;
  isGenerating: boolean;
}

/**
 * Centered conversation transcript displaying messages and auto-scrolling to the bottom.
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
  }, [messages.length, apiNotice]);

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

      {apiNotice && (
        <div
          role="status"
          className="text-[14px] leading-6 text-[var(--text-secondary)]"
        >
          {apiNotice}
        </div>
      )}

      <div ref={bottomRef} />
    </div>
  );
}
