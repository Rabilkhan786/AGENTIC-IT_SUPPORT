import { useEffect, useRef, useState } from 'react';
import { X } from 'lucide-react';
import { RecentArtifacts } from '@/components/Artifacts/RecentArtifacts';
import { ChatComposer } from '@/components/Chat/ChatComposer';
import { ChatHeader } from '@/components/Chat/ChatHeader';
import { ChatMessages } from '@/components/Chat/ChatMessages';
import { SupportCategories } from '@/components/Chat/SupportCategories';
import { WelcomeScreen } from '@/components/Chat/WelcomeScreen';
import type { ThemeMode } from '@/components/Common/ThemeToggle';
import AnimatedContent from '@/components/ReactBits/AnimatedContent';
import FadeContent from '@/components/ReactBits/FadeContent';
import {
  Sidebar,
  type SidebarNavSection,
} from '@/components/Sidebar/Sidebar';
import {
  sendChatMessage,
  type ArtifactItem,
  type ChatAttachment,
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

function formatShortDate(iso: string): string {
  try {
    return new Date(iso).toLocaleDateString(undefined, {
      month: 'short',
      day: 'numeric',
    });
  } catch {
    return 'Today';
  }
}

const SECTION_COPY: Record<
  Exclude<SidebarNavSection, 'chat'>,
  { title: string; description: string }
> = {
  projects: {
    title: 'Projects',
    description:
      'Group conversations, instructions, and files by project workspace. Select a project from the composer toolbar or start a new chat.',
  },
  library: {
    title: 'Your Library',
    description:
      'Files and code artifacts shared during your active workspace sessions appear here once created.',
  },
  explore: {
    title: 'Explore',
    description:
      'Discover workspace assistant workflows once backend capabilities are connected.',
  },
  plugins: {
    title: 'Plugins',
    description:
      'Connected tools and integrations will be listed here when enabled by your workspace.',
  },
};

/**
 * Main AI Assistant desktop-grade workspace with collapsible sidebar,
 * centered welcome + composer + artifacts layout, and theme switching.
 */
export function Chat() {
  const [theme, setTheme] = useState<ThemeMode>(getInitialTheme);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [activeNav, setActiveNav] = useState<SidebarNavSection>('chat');

  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [artifacts, setArtifacts] = useState<ArtifactItem[]>([]);
  const [previewArtifact, setPreviewArtifact] = useState<ArtifactItem | null>(
    null,
  );

  const [inputValue, setInputValue] = useState('');
  const [attachments, setAttachments] = useState<ChatAttachment[]>([]);
  const [apiNotice, setApiNotice] = useState<string | null>(null);
  const [isGenerating, setIsGenerating] = useState(false);
  const [focusTrigger, setFocusTrigger] = useState(0);

  const [projectId, setProjectId] = useState('default');
  const [model, setModel] = useState('standard');
  const [responseMode, setResponseMode] = useState('manual');

  const abortControllerRef = useRef<AbortController | null>(null);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, theme);
    } catch {
      // Ignore storage persistence errors.
    }
  }, [theme]);

  const activeSession =
    sessions.find((session) => session.id === activeSessionId) ?? null;
  const messages: ChatMessage[] = activeSession?.messages ?? [];
  const hasMessages = messages.length > 0;

  function handleToggleTheme() {
    setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'));
  }

  function handleNewChat() {
    abortControllerRef.current?.abort();
    setActiveNav('chat');
    setActiveSessionId(null);
    setInputValue('');
    setAttachments([]);
    setApiNotice(null);
    setIsGenerating(false);
    setFocusTrigger((prev) => prev + 1);
  }

  function handleSelectCategory(prompt: string) {
    setActiveNav('chat');
    setInputValue(prompt);
    setFocusTrigger((prev) => prev + 1);
  }

  function handleAddAttachments(files: FileList) {
    const nextAttachments: ChatAttachment[] = Array.from(files).map((file) => ({
      id: createLocalId('att'),
      name: file.name,
      size: file.size,
      type: file.type,
    }));
    setAttachments((prev) => [...prev, ...nextAttachments]);
  }

  function handleRemoveAttachment(attachmentId: string) {
    setAttachments((prev) => prev.filter((item) => item.id !== attachmentId));
  }

  function handleStopGeneration() {
    abortControllerRef.current?.abort();
    setIsGenerating(false);
  }

  function handleRenameSession(sessionId: string, nextTitle: string) {
    setSessions((prev) =>
      prev.map((session) =>
        session.id === sessionId ? { ...session, title: nextTitle } : session,
      ),
    );
  }

  function handleDeleteSession(sessionId: string) {
    setSessions((prev) => prev.filter((session) => session.id !== sessionId));
    if (activeSessionId === sessionId) {
      setActiveSessionId(null);
      setApiNotice(null);
    }
  }

  function handleClearChats() {
    setSessions([]);
    setActiveSessionId(null);
    setApiNotice(null);
  }

  async function submitPrompt(
    promptText: string,
    promptAttachments: ChatAttachment[],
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
        attachments:
          promptAttachments.length > 0 ? [...promptAttachments] : undefined,
      };

      if (!targetSessionId) {
        const newSessionId = createLocalId('chat');
        const titleSource =
          promptText || promptAttachments[0]?.name || 'New Chat';
        const newSession: ChatSession = {
          id: newSessionId,
          title: titleSource.slice(0, 48),
          updatedAt: timestamp,
          projectId,
          messages: [userMessage],
        };
        setSessions((prev) => [newSession, ...prev]);
        setActiveSessionId(newSessionId);
        targetSessionId = newSessionId;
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

      if (promptAttachments.length > 0) {
        const dateLabel = formatShortDate(timestamp);
        const attachmentArtifacts: ArtifactItem[] = promptAttachments.map(
          (file) => ({
            id: createLocalId('art'),
            title: file.name,
            kind: 'attachment',
            preview: `${file.type || 'file'} · ${Math.max(1, Math.round(file.size / 1024))} KB`,
            updatedAt: dateLabel,
          }),
        );
        setArtifacts((prev) => [...attachmentArtifacts, ...prev]);
      }
    }

    const controller = new AbortController();
    abortControllerRef.current = controller;
    setIsGenerating(true);

    try {
      const result = await sendChatMessage({
        conversationId: targetSessionId,
        content: promptText,
        attachments: promptAttachments,
        projectId,
        model,
        responseMode,
        signal: controller.signal,
      });
      setApiNotice(result.notice);
    } finally {
      setIsGenerating(false);
    }
  }

  async function handleSend() {
    const trimmed = inputValue.trim();
    if ((!trimmed && attachments.length === 0) || isGenerating) {
      return;
    }

    const currentAttachments = [...attachments];
    setActiveNav('chat');
    setInputValue('');
    setAttachments([]);

    await submitPrompt(trimmed, currentAttachments, true);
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
      lastUserMessage.attachments ?? [],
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
        activeNav={activeNav}
        onSelectNav={(nav) => setActiveNav(nav)}
        sessions={sessions}
        activeSessionId={activeSessionId}
        onSelectSession={(sessionId) => {
          setActiveNav('chat');
          setActiveSessionId(sessionId);
          setApiNotice(null);
        }}
        onRenameSession={handleRenameSession}
        onDeleteSession={handleDeleteSession}
        onClearChats={handleClearChats}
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

        {activeNav !== 'chat' ? (
          <main className="flex min-h-0 flex-1 flex-col overflow-y-auto px-4 py-8 sm:px-6">
            <AnimatedContent
              key={activeNav}
              trigger="mount"
              distance={10}
              duration={0.3}
              className="mx-auto w-full max-w-[720px]"
            >
              <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-6">
                <h1 className="text-lg font-semibold text-[var(--text-primary)]">
                  {SECTION_COPY[activeNav].title}
                </h1>
                <p className="mt-2 text-sm leading-6 text-[var(--text-secondary)]">
                  {SECTION_COPY[activeNav].description}
                </p>
                <button
                  type="button"
                  onClick={handleNewChat}
                  className="mt-5 inline-flex min-h-[40px] items-center rounded-xl bg-[var(--accent)] px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-[var(--accent-hover)] sm:text-sm"
                >
                  New Chat
                </button>
              </div>
            </AnimatedContent>
          </main>
        ) : hasMessages ? (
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
                attachments={attachments}
                onAddAttachments={handleAddAttachments}
                onRemoveAttachment={handleRemoveAttachment}
                onSend={() => void handleSend()}
                onStop={handleStopGeneration}
                onNewChat={handleNewChat}
                isGenerating={isGenerating}
                projectId={projectId}
                onProjectChange={setProjectId}
                model={model}
                onModelChange={setModel}
                responseMode={responseMode}
                onResponseModeChange={setResponseMode}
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
                attachments={attachments}
                onAddAttachments={handleAddAttachments}
                onRemoveAttachment={handleRemoveAttachment}
                onSend={() => void handleSend()}
                onStop={handleStopGeneration}
                onNewChat={handleNewChat}
                isGenerating={isGenerating}
                projectId={projectId}
                onProjectChange={setProjectId}
                model={model}
                onModelChange={setModel}
                responseMode={responseMode}
                onResponseModeChange={setResponseMode}
                focusTrigger={focusTrigger}
              />

              <SupportCategories
                theme={theme}
                onSelectCategory={handleSelectCategory}
              />

              <RecentArtifacts
                artifacts={artifacts}
                onSelectArtifact={(item) => setPreviewArtifact(item)}
              />
            </AnimatedContent>
          </main>
        )}
      </div>

      {previewArtifact && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={previewArtifact.title}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4"
        >
          <FadeContent
            trigger="mount"
            effect="fade"
            duration={0.22}
            className="w-full max-w-md"
          >
            <div className="w-full rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-sidebar)] p-5">
              <div className="flex items-center justify-between gap-3">
                <h2 className="truncate text-sm font-semibold text-[var(--text-primary)]">
                  {previewArtifact.title}
                </h2>
                <button
                  type="button"
                  onClick={() => setPreviewArtifact(null)}
                  aria-label="Close artifact preview"
                  className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                Modified {previewArtifact.updatedAt}
              </p>
              <div className="mt-4 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-3 font-mono text-xs text-[var(--text-primary)]">
                {previewArtifact.preview}
              </div>
            </div>
          </FadeContent>
        </div>
      )}
    </div>
  );
}

export default Chat;
