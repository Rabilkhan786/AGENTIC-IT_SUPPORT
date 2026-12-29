import { useEffect, useRef, useState } from 'react';
import { ChatComposer } from '@/components/Chat/ChatComposer';
import { ChatHeader } from '@/components/Chat/ChatHeader';
import { ChatMessages } from '@/components/Chat/ChatMessages';
import { SupportCategories } from '@/components/Chat/SupportCategories';
import { WelcomeScreen } from '@/components/Chat/WelcomeScreen';
import type { ThemeMode } from '@/components/Common/ThemeToggle';
import AnimatedContent from '@/components/ReactBits/AnimatedContent';
import {
  Sidebar,
} from '@/components/Sidebar/Sidebar';
import {
  ChatApiError,
  createConversation,
  getConversation,
  listConversations,
  sendChatMessage,
  type ChatMessage,
  type ChatSession,
} from '@/services/chatApi';

const THEME_STORAGE_KEY = 'ai-assistant-theme';

function getInitialTheme(): ThemeMode {
  try {
    const saved = window.localStorage.getItem(THEME_STORAGE_KEY);
    if (saved === 'light' || saved === 'dark') {
      return saved;
    }
  } catch {
    // Ignore storage access failures in restricted environments.
  }
  return 'dark';
}

function createLocalId(prefix: string): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

/**
 * Main AI Assistant desktop-grade workspace with collapsible sidebar,
 * centered welcome and conversation layout backed by the FastAPI API.
 */
export function Chat() {
  const [theme, setTheme] = useState<ThemeMode>(getInitialTheme);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [inputValue, setInputValue] = useState('');
  const [apiNotice, setApiNotice] = useState<string | null>(null);
  const [isGenerating, setIsGenerating] = useState(false);
  const [focusTrigger, setFocusTrigger] = useState(0);

  const abortControllerRef = useRef<AbortController | null>(null);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, theme);
    } catch {
      // Ignore storage persistence errors.
    }
  }, [theme]);

  useEffect(() => {
    let cancelled = false;
    void listConversations()
      .then((loadedSessions) => {
        if (!cancelled) {
          setSessions((currentSessions) => {
            const merged = new Map(
              loadedSessions.map((session) => [session.id, session]),
            );
            currentSessions.forEach((session) => {
              if (!merged.has(session.id)) {
                merged.set(session.id, session);
              }
            });
            return [...merged.values()].sort(
              (left, right) =>
                Date.parse(right.updatedAt) - Date.parse(left.updatedAt),
            );
          });
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setApiNotice(
            error instanceof ChatApiError
              ? error.message
              : 'Conversations could not be loaded.',
          );
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const activeSession =
    sessions.find((session) => session.id === activeSessionId) ?? null;
  const messages: ChatMessage[] = activeSession?.messages ?? [];
  const hasMessages = messages.length > 0;

  function handleToggleTheme() {
    setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'));
  }

  function handleNewChat() {
    abortControllerRef.current?.abort();
    setActiveSessionId(null);
    setInputValue('');
    setApiNotice(null);
    setIsGenerating(false);
    setFocusTrigger((prev) => prev + 1);
  }

  function handleSelectCategory(prompt: string) {
    setInputValue(prompt);
    setFocusTrigger((prev) => prev + 1);
  }

  function handleStopGeneration() {
    abortControllerRef.current?.abort();
    setIsGenerating(false);
  }

  async function handleSelectSession(sessionId: string) {
    setActiveSessionId(sessionId);
    setApiNotice(null);
    const session = sessions.find((item) => item.id === sessionId);
    if (session && session.messages.length > 0) {
      return;
    }
    try {
      const loadedSession = await getConversation(sessionId);
      setSessions((prev) =>
        prev.map((item) => (item.id === sessionId ? loadedSession : item)),
      );
    } catch (error: unknown) {
      setApiNotice(
        error instanceof ChatApiError
          ? error.message
          : 'The conversation could not be loaded.',
      );
    }
  }

  async function submitPrompt(
    promptText: string,
    appendUserMessage: boolean,
  ) {
    const timestamp = new Date().toISOString();
    let targetSessionId = activeSessionId;

    if (appendUserMessage) {
      const userMessage: ChatMessage = {
        id: createLocalId('msg'),
        role: 'user',
        content: promptText,
        createdAt: timestamp,
      };

      if (!targetSessionId) {
        const titleSource = promptText || 'New Chat';
        targetSessionId = await createConversation(titleSource);
        const newSession: ChatSession = {
          id: targetSessionId,
          title: titleSource.slice(0, 48),
          updatedAt: timestamp,
          messages: [userMessage],
        };
        setSessions((prev) => [newSession, ...prev]);
        setActiveSessionId(targetSessionId);
      } else {
        setSessions((prev) =>
          prev.map((session) =>
            session.id === targetSessionId
              ? {
                  ...session,
                  updatedAt: timestamp,
                  messages: [...session.messages, userMessage],
                }
              : session,
          ),
        );
      }

    }

    if (!targetSessionId) {
      return;
    }

    const controller = new AbortController();
    abortControllerRef.current = controller;
    setIsGenerating(true);

    try {
      const result = await sendChatMessage({
        conversationId: targetSessionId,
        content: promptText,
        signal: controller.signal,
      });
      if (result.notice) {
        setApiNotice(result.notice);
      }
      if (result.message) {
        setSessions((prev) =>
          prev.map((session) =>
            session.id === targetSessionId
              ? {
                  ...session,
                  updatedAt: result.message?.createdAt ?? session.updatedAt,
                  messages: [...session.messages, result.message!],
                }
              : session,
          ),
        );
      }
    } catch (error: unknown) {
      setApiNotice(
        error instanceof ChatApiError
          ? error.message
          : 'The message could not be sent.',
      );
    } finally {
      setIsGenerating(false);
    }
  }

  async function handleSend() {
    const trimmed = inputValue.trim();
    if (!trimmed || isGenerating) {
      return;
    }

    setInputValue('');

    await submitPrompt(trimmed, true);
  }

  async function handleRegenerateLast() {
    if (isGenerating || messages.length === 0) {
      return;
    }
    const lastUserMessage = [...messages]
      .reverse()
      .find((item) => item.role === 'user');
    if (!lastUserMessage) {
      return;
    }
    await submitPrompt(
      lastUserMessage.content,
      false,
    );
  }

  return (
    <div className="flex h-dvh w-full overflow-hidden bg-[var(--bg-main)] text-[var(--text-primary)]">
      <Sidebar
        collapsed={sidebarCollapsed}
        mobileOpen={mobileMenuOpen}
        onToggleCollapsed={() => setSidebarCollapsed((prev) => !prev)}
        onCloseMobile={() => setMobileMenuOpen(false)}
        sessions={sessions}
        activeSessionId={activeSessionId}
        onSelectSession={(sessionId) => void handleSelectSession(sessionId)}
        onNewChat={handleNewChat}
        theme={theme}
        onToggleTheme={handleToggleTheme}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <ChatHeader
          title={activeSession?.title ?? 'AI Assistant'}
          onOpenMobileMenu={() => setMobileMenuOpen(true)}
          onNewChat={handleNewChat}
          theme={theme}
          onToggleTheme={handleToggleTheme}
        />

        {hasMessages ? (
          <main className="flex min-h-0 flex-1 flex-col">
            <div className="min-h-0 flex-1 overflow-y-auto px-4 py-4 sm:px-6">
              <AnimatedContent
                key={`chat-${activeSessionId ?? 'active'}`}
                trigger="mount"
                distance={8}
                duration={0.28}
              >
                <ChatMessages
                  messages={messages}
                  apiNotice={apiNotice}
                  onRegenerateLast={() => void handleRegenerateLast()}
                  isGenerating={isGenerating}
                />
              </AnimatedContent>
            </div>

            <div className="shrink-0 bg-[var(--bg-main)] px-4 pt-2 pb-[max(16px,env(safe-area-inset-bottom))] sm:px-6">
              <ChatComposer
                value={inputValue}
                onChange={setInputValue}
                onSend={() => void handleSend()}
                onStop={handleStopGeneration}
                isGenerating={isGenerating}
                focusTrigger={focusTrigger}
              />
            </div>
          </main>
        ) : (
          <main className="flex min-h-0 flex-1 flex-col overflow-y-auto px-4 pb-[max(20px,env(safe-area-inset-bottom))] sm:px-6">
            <AnimatedContent
              key="welcome-view"
              trigger="mount"
              distance={8}
              duration={0.3}
              className="mx-auto my-auto flex w-full max-w-[720px] flex-col gap-5 py-6 sm:gap-6"
            >
              <WelcomeScreen />

              <ChatComposer
                value={inputValue}
                onChange={setInputValue}
                onSend={() => void handleSend()}
                onStop={handleStopGeneration}
                isGenerating={isGenerating}
                focusTrigger={focusTrigger}
              />

              <SupportCategories
                theme={theme}
                onSelectCategory={handleSelectCategory}
              />

            </AnimatedContent>
          </main>
        )}
      </div>
    </div>
  );
}

export default Chat;
