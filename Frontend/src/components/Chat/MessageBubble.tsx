import { Fragment, useState, type ReactNode } from 'react';
import { Check, Copy, RotateCcw } from 'lucide-react';
import FadeContent from '@/components/ReactBits/FadeContent';
import { getCitationSource, type ChatMessage } from '@/services/chatApi';

export interface MessageBubbleProps {
  message: ChatMessage;
  onRegenerate?: () => void;
  isGenerating?: boolean;
}

const CODE_KEYWORDS = new Set([
  'const',
  'let',
  'var',
  'function',
  'return',
  'if',
  'else',
  'for',
  'while',
  'import',
  'from',
  'export',
  'default',
  'type',
  'interface',
  'async',
  'await',
  'def',
  'class',
  'true',
  'false',
  'null',
  'undefined',
]);

function highlightCodeLine(line: string): ReactNode {
  const trimmed = line.trimStart();
  if (trimmed.startsWith('//') || trimmed.startsWith('#')) {
    return <span className="text-[var(--text-secondary)]">{line}</span>;
  }

  const tokens = line.split(/(\s+|[(){}[\].,:;="'`])/);
  return tokens.map((token, idx) => {
    if (CODE_KEYWORDS.has(token)) {
      return (
        <span key={idx} className="text-[var(--accent)]">
          {token}
        </span>
      );
    }
    if (/^\d+(\.\d+)?$/.test(token)) {
      return (
        <span key={idx} className="text-[#60A5FA]">
          {token}
        </span>
      );
    }
    return <Fragment key={idx}>{token}</Fragment>;
  });
}

function renderInlineMarkdown(text: string): ReactNode[] {
  const segments = text.split(/(`[^`]+`|\*\*[^*]+\*\*)/g);
  return segments.map((part, idx) => {
    if (part.startsWith('`') && part.endsWith('`') && part.length >= 2) {
      return (
        <code
          key={idx}
          className="rounded bg-[var(--code-bg)] px-1.5 py-0.5 font-mono text-[13px] text-[var(--accent)]"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith('**') && part.endsWith('**') && part.length >= 4) {
      return (
        <strong key={idx} className="font-semibold text-[var(--text-primary)]">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return <Fragment key={idx}>{part}</Fragment>;
  });
}

interface CodeBlockProps {
  language: string;
  code: string;
}

function CodeBlock({ language, code }: CodeBlockProps) {
  const [copied, setCopied] = useState(false);

  async function handleCopyCode() {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      setCopied(false);
    }
  }

  const lines = code.split('\n');

  return (
    <div className="my-3 overflow-hidden rounded-xl border border-[var(--border-subtle)] bg-[var(--code-bg)]">
      <div className="flex items-center justify-between border-b border-[var(--border-subtle)] px-3 py-1.5 text-xs text-[var(--text-secondary)]">
        <span>{language || 'code'}</span>
        <button
          type="button"
          onClick={() => void handleCopyCode()}
          className="inline-flex items-center gap-1 rounded px-2 py-0.5 text-xs text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
        >
          {copied ? (
            <>
              <Check className="h-3.5 w-3.5 text-emerald-400" />
              <span>Copied</span>
            </>
          ) : (
            <>
              <Copy className="h-3.5 w-3.5" />
              <span>Copy</span>
            </>
          )}
        </button>
      </div>
      <pre className="overflow-x-auto p-3 font-mono text-[13px] leading-5 text-[var(--text-primary)]">
        <code>
          {lines.map((line, idx) => (
            <div key={idx}>{highlightCodeLine(line) || '\u00A0'}</div>
          ))}
        </code>
      </pre>
    </div>
  );
}

function MarkdownContent({ content }: { content: string }) {
  const parts = content.split(/```([a-zA-Z0-9_-]*)\n([\s\S]*?)```/g);
  const nodes: ReactNode[] = [];

  for (let i = 0; i < parts.length; i += 3) {
    const textChunk = parts[i];
    if (textChunk) {
      const lines = textChunk.split('\n');
      nodes.push(
        <div key={`txt-${i}`} className="space-y-2.5">
          {lines.map((line, lineIdx) => {
            const stepMatch = /^(\d+)\.\s+(.*)$/.exec(line);
            if (stepMatch) {
              const stepNum = stepMatch[1];
              const stepBody = stepMatch[2] ?? '';
              return (
                <FadeContent
                  key={lineIdx}
                  trigger="mount"
                  effect="fade"
                  duration={0.28}
                  delay={Math.min(lineIdx * 0.05, 0.35)}
                >
                  <div className="flex items-start gap-2.5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] px-3 py-2.5">
                    <span
                      aria-hidden="true"
                      className="mt-0.5 inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full border border-[var(--accent)]/40 bg-[var(--accent)]/15 text-[11px] font-semibold text-[var(--accent)]"
                    >
                      {stepNum}
                    </span>
                    <p className="min-w-0 flex-1 whitespace-pre-wrap break-words">
                      {renderInlineMarkdown(stepBody)}
                    </p>
                  </div>
                </FadeContent>
              );
            }
            if (line.startsWith('### ')) {
              return (
                <FadeContent
                  key={lineIdx}
                  trigger="mount"
                  effect="fade"
                  duration={0.26}
                  delay={Math.min(lineIdx * 0.04, 0.25)}
                >
                  <h3 className="pt-1 text-base font-semibold">
                    {renderInlineMarkdown(line.slice(4))}
                  </h3>
                </FadeContent>
              );
            }
            if (line.startsWith('## ')) {
              return (
                <FadeContent
                  key={lineIdx}
                  trigger="mount"
                  effect="fade"
                  duration={0.26}
                  delay={Math.min(lineIdx * 0.04, 0.25)}
                >
                  <h2 className="pt-1 text-lg font-semibold">
                    {renderInlineMarkdown(line.slice(3))}
                  </h2>
                </FadeContent>
              );
            }
            if (line.startsWith('- ') || line.startsWith('* ')) {
              return (
                <p key={lineIdx} className="flex gap-2.5 pl-2">
                  <span aria-hidden="true" className="text-[var(--text-secondary)]">
                    •
                  </span>
                  <span>{renderInlineMarkdown(line.slice(2))}</span>
                </p>
              );
            }
            if (!line.trim()) {
              return <div key={lineIdx} className="h-1" />;
            }
            return (
              <p key={lineIdx} className="whitespace-pre-wrap break-words">
                {renderInlineMarkdown(line)}
              </p>
            );
          })}
        </div>,
      );
    }

    const lang = parts[i + 1];
    const code = parts[i + 2];
    if (code !== undefined) {
      nodes.push(
        <FadeContent key={`code-${i}`} trigger="mount" effect="fade" duration={0.3}>
          <CodeBlock language={lang ?? ''} code={code} />
        </FadeContent>,
      );
    }
  }

  return <>{nodes}</>;
}

/**
 * Conversation message with right-aligned blue user pill and borderless
 * assistant prose revealing troubleshooting steps smoothly with FadeContent.
 */
export function MessageBubble({
  message,
  onRegenerate,
  isGenerating = false,
}: MessageBubbleProps) {
  const [copied, setCopied] = useState(false);
  const [citationDetails, setCitationDetails] = useState<Record<string, string>>(
    {},
  );
  const isUser = message.role === 'user';

  async function handleCopyMessage() {
    if (!message.content) {
      return;
    }
    try {
      await navigator.clipboard.writeText(message.content);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      setCopied(false);
    }
  }

  if (isUser) {
    return (
      <FadeContent trigger="mount" effect="fade" duration={0.28}>
        <div className="group ml-auto flex max-w-[85%] flex-col items-end gap-2 sm:max-w-[75%]">
          {message.content && (
            <div className="rounded-3xl bg-[var(--user-bubble)] px-5 py-2.5 text-[15px] leading-6 text-[var(--user-bubble-text)]">
              <p className="whitespace-pre-wrap break-words">{message.content}</p>
            </div>
          )}
        </div>
      </FadeContent>
    );
  }

  return (
    <FadeContent trigger="mount" effect="fade" duration={0.34}>
      <div className="group w-full">
        <div className="text-[15px] leading-7 text-[var(--text-primary)]">
          <MarkdownContent content={message.content} />
        </div>

        {message.supportStatus &&
          (message.supportStatus.ticketReference ||
            message.supportStatus.ticketStatus ||
            message.supportStatus.handoffStatus ||
            message.supportStatus.nextStep) && (
            <div className="mt-3 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-3 py-2 text-xs text-[var(--text-secondary)]">
              {message.supportStatus.ticketReference && (
                <p>Ticket: {message.supportStatus.ticketReference}</p>
              )}
              {message.supportStatus.ticketStatus && (
                <p>Status: {message.supportStatus.ticketStatus}</p>
              )}
              {message.supportStatus.handoffStatus && (
                <p>Handoff: {message.supportStatus.handoffStatus}</p>
              )}
              {message.supportStatus.nextStep && (
                <p>Next step: {message.supportStatus.nextStep}</p>
              )}
            </div>
          )}

        {message.citations && message.citations.length > 0 && (
          <div
            className="mt-3 flex flex-wrap gap-2"
            aria-label="Verified citations"
          >
            {message.citations.map((citation) => {
              const detail = citationDetails[citation.id];
              return (
                <div key={citation.id} className="max-w-full">
                  <button
                    type="button"
                    onClick={() => {
                      if (!message.conversationId || detail) {
                        return;
                      }
                      void getCitationSource(
                        message.conversationId,
                        citation.id,
                      )
                        .then((source) =>
                          setCitationDetails((prev) => ({
                            ...prev,
                            [citation.id]:
                              source.content || source.sourceUrl || source.title,
                          })),
                        )
                        .catch(() =>
                          setCitationDetails((prev) => ({
                            ...prev,
                            [citation.id]: 'Citation source is unavailable.',
                          })),
                        );
                    }}
                    className="rounded-lg border border-[var(--border-subtle)] px-2.5 py-1 text-left text-xs text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                  >
                    Verified source: {citation.title}
                  </button>
                  {detail && (
                    <p className="mt-1 whitespace-pre-wrap rounded-lg bg-[var(--bg-secondary)] p-2 text-xs leading-5 text-[var(--text-secondary)]">
                      {detail}
                    </p>
                  )}
                </div>
              );
            })}
          </div>
        )}

        <div className="mt-2 flex items-center gap-1">
          <button
            type="button"
            onClick={() => void handleCopyMessage()}
            aria-label="Copy response"
            title="Copy response"
            className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
          >
            {copied ? (
              <Check className="h-4 w-4 text-emerald-400" />
            ) : (
              <Copy className="h-4 w-4" />
            )}
          </button>
          {onRegenerate && (
            <button
              type="button"
              onClick={onRegenerate}
              disabled={isGenerating}
              aria-label="Regenerate response"
              title="Regenerate response"
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)] disabled:opacity-40"
            >
              <RotateCcw className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>
    </FadeContent>
  );
}
