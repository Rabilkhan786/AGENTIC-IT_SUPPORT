import { useEffect, useRef, useState } from 'react';
import { ArrowUp, Mic, MicOff, Paperclip, Plus, Square, X } from 'lucide-react';
import { Dropdown, type DropdownOption } from '@/components/Common/Dropdown';
import { IconButton } from '@/components/Common/IconButton';
import type { ChatAttachment } from '@/services/chatApi';

export interface ChatComposerProps {
  value: string;
  onChange: (value: string) => void;
  attachments: ChatAttachment[];
  onAddAttachments: (files: FileList) => void;
  onRemoveAttachment: (attachmentId: string) => void;
  onSend: () => void;
  onStop: () => void;
  onNewChat: () => void;
  isGenerating: boolean;
  projectId: string;
  onProjectChange: (value: string) => void;
  model: string;
  onModelChange: (value: string) => void;
  responseMode: string;
  onResponseModeChange: (value: string) => void;
  focusTrigger?: number;
}

const PROJECT_OPTIONS: DropdownOption[] = [
  { value: 'default', label: 'Project' },
  { value: 'workspace', label: 'Workspace' },
  { value: 'engineering', label: 'Engineering Docs' },
  { value: 'design', label: 'Design System' },
];

const MODEL_OPTIONS: DropdownOption[] = [
  { value: 'standard', label: 'Standard' },
  { value: 'fast', label: 'Fast' },
  { value: 'reasoning', label: 'Reasoning' },
];

const MODE_OPTIONS: DropdownOption[] = [
  { value: 'manual', label: 'Manual' },
  { value: 'concise', label: 'Concise' },
  { value: 'detailed', label: 'Detailed' },
];

const MAX_TEXTAREA_HEIGHT_PX = 180;

interface SpeechRecognitionAlternativeLike {
  transcript: string;
}

interface SpeechRecognitionResultLike {
  0?: SpeechRecognitionAlternativeLike;
}

interface SpeechRecognitionEventLike {
  results: ArrayLike<SpeechRecognitionResultLike>;
}

interface SpeechRecognitionInstance {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

type SpeechRecognitionConstructor = new () => SpeechRecognitionInstance;

function getSpeechRecognition(): SpeechRecognitionConstructor | null {
  if (typeof window === 'undefined') {
    return null;
  }
  const win = window as unknown as {
    SpeechRecognition?: SpeechRecognitionConstructor;
    webkitSpeechRecognition?: SpeechRecognitionConstructor;
  };
  return win.SpeechRecognition ?? win.webkitSpeechRecognition ?? null;
}

/**
 * Rounded desktop-grade message composer with bottom-left plus/attachment
 * controls, microphone dictation when supported, send/stop button, and toolbar.
 */
export function ChatComposer({
  value,
  onChange,
  attachments,
  onAddAttachments,
  onRemoveAttachment,
  onSend,
  onStop,
  onNewChat,
  isGenerating,
  projectId,
  onProjectChange,
  model,
  onModelChange,
  responseMode,
  onResponseModeChange,
  focusTrigger = 0,
}: ChatComposerProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const recognitionRef = useRef<SpeechRecognitionInstance | null>(null);
  const [actionsOpen, setActionsOpen] = useState(false);
  const [isListening, setIsListening] = useState(false);

  const SpeechRecognitionCtor = getSpeechRecognition();
  const speechSupported = SpeechRecognitionCtor !== null;
  const canSend =
    !isGenerating && (value.trim().length > 0 || attachments.length > 0);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) {
      return;
    }
    el.style.height = 'auto';
    const nextHeight = Math.min(el.scrollHeight, MAX_TEXTAREA_HEIGHT_PX);
    el.style.height = `${nextHeight}px`;
  }, [value]);

  useEffect(() => {
    if (focusTrigger > 0) {
      textareaRef.current?.focus();
    }
  }, [focusTrigger]);

  useEffect(() => {
    if (!actionsOpen) {
      return;
    }
    function handleOutsideClick(event: MouseEvent) {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target as Node)
      ) {
        setActionsOpen(false);
      }
    }
    function handleEscape(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        setActionsOpen(false);
      }
    }
    document.addEventListener('mousedown', handleOutsideClick);
    window.addEventListener('keydown', handleEscape);
    return () => {
      document.removeEventListener('mousedown', handleOutsideClick);
      window.removeEventListener('keydown', handleEscape);
    };
  }, [actionsOpen]);

  useEffect(() => {
    return () => {
      recognitionRef.current?.stop();
    };
  }, []);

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

  function handleFileChange(event: React.ChangeEvent<HTMLInputElement>) {
    const files = event.target.files;
    if (files && files.length > 0) {
      onAddAttachments(files);
    }
    event.target.value = '';
  }

  function toggleVoiceInput() {
    if (!SpeechRecognitionCtor) {
      return;
    }
    if (isListening) {
      recognitionRef.current?.stop();
      setIsListening(false);
      return;
    }
    const recognition = new SpeechRecognitionCtor();
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.lang = 'en-US';
    recognition.onresult = (event) => {
      const transcript = event.results[0]?.[0]?.transcript?.trim();
      if (transcript) {
        onChange(value ? `${value.trimEnd()} ${transcript}` : transcript);
      }
    };
    recognition.onerror = () => setIsListening(false);
    recognition.onend = () => setIsListening(false);
    recognitionRef.current = recognition;
    setIsListening(true);
    recognition.start();
  }

  return (
    <div ref={containerRef} className="relative mx-auto w-full max-w-[720px]">
      {actionsOpen && (
        <div
          role="menu"
          aria-label="Composer actions"
          className="absolute bottom-full left-0 z-40 mb-2 w-48 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-sidebar)] p-1.5"
        >
          <button
            type="button"
            role="menuitem"
            onClick={() => {
              setActionsOpen(false);
              fileInputRef.current?.click();
            }}
            className="flex min-h-[38px] w-full items-center rounded-lg px-3 py-1.5 text-left text-xs font-medium text-[var(--text-primary)] hover:bg-[var(--bg-hover)] sm:text-[13px]"
          >
            Attach files
          </button>
          <button
            type="button"
            role="menuitem"
            onClick={() => {
              setActionsOpen(false);
              onNewChat();
            }}
            className="flex min-h-[38px] w-full items-center rounded-lg px-3 py-1.5 text-left text-xs font-medium text-[var(--text-primary)] hover:bg-[var(--bg-hover)] sm:text-[13px]"
          >
            Start new chat
          </button>
        </div>
      )}

      <div
        data-testid="chat-composer"
        className="flex flex-col gap-3 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-composer)] p-3.5 transition-colors focus-within:border-[var(--text-secondary)] sm:p-4"
      >
        {attachments.length > 0 && (
          <ul
            aria-label="Selected attachments"
            className="flex flex-wrap gap-2"
          >
            {attachments.map((file) => (
              <li
                key={file.id}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-2.5 py-1 text-xs text-[var(--text-primary)]"
              >
                <span className="max-w-[180px] truncate">{file.name}</span>
                <button
                  type="button"
                  onClick={() => onRemoveAttachment(file.id)}
                  aria-label={`Remove ${file.name}`}
                  className="inline-flex h-4 w-4 items-center justify-center rounded text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                >
                  <X className="h-3 w-3" />
                </button>
              </li>
            ))}
          </ul>
        )}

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

        <input
          ref={fileInputRef}
          type="file"
          multiple
          onChange={handleFileChange}
          className="sr-only"
          aria-label="Upload attachment"
        />

        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-1">
            <IconButton
              label="More actions"
              aria-expanded={actionsOpen}
              onClick={() => setActionsOpen((prev) => !prev)}
            >
              <Plus className="h-4 w-4" />
            </IconButton>

            <IconButton
              label="Attach file"
              onClick={() => fileInputRef.current?.click()}
            >
              <Paperclip className="h-4 w-4" />
            </IconButton>
          </div>

          <div className="flex items-center gap-1.5">
            <IconButton
              label={
                !speechSupported
                  ? 'Microphone unavailable in this browser'
                  : isListening
                    ? 'Stop voice input'
                    : 'Start voice input'
              }
              disabled={!speechSupported}
              active={isListening}
              onClick={toggleVoiceInput}
            >
              {speechSupported ? (
                <Mic className="h-4 w-4" />
              ) : (
                <MicOff className="h-4 w-4" />
              )}
            </IconButton>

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

      <div
        aria-label="Composer toolbar"
        className="mt-2 flex items-center justify-between gap-2 px-1"
      >
        <Dropdown
          label="Select project"
          value={projectId}
          options={PROJECT_OPTIONS}
          onChange={onProjectChange}
          align="left"
        />

        <div className="flex items-center gap-1 sm:gap-2">
          <Dropdown
            label="Select AI model"
            value={model}
            options={MODEL_OPTIONS}
            onChange={onModelChange}
            align="right"
          />
          <div className="hidden min-[360px]:block">
            <Dropdown
              label="Select response mode"
              value={responseMode}
              options={MODE_OPTIONS}
              onChange={onResponseModeChange}
              align="right"
            />
          </div>
        </div>
      </div>
    </div>
  );
}
