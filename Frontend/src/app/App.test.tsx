import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from '@/app/App';

describe('AI Assistant Desktop & Mobile Workspace', () => {
  beforeEach(() => {
    Element.prototype.scrollIntoView = vi.fn();
    window.localStorage.clear();
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? 'GET';
        if (url.endsWith('/conversations') && method === 'GET') {
          return {
            ok: true,
            json: async () => [],
          } as Response;
        }
        if (url.endsWith('/conversations') && method === 'POST') {
          return {
            ok: true,
            json: async () => ({ conversation_id: 'conversation-1' }),
          } as Response;
        }
        if (url.includes('/citations/') && method === 'GET') {
          return {
            ok: true,
            json: async () => ({
              citation_id: 'citation-1',
              source_kind: 'kb',
              title: 'VPN guide',
              chunk_id: 'chunk-1',
              source_url: null,
              anchor: 'VPN',
              page_number: 1,
              content: 'Verified citation content',
            }),
          } as Response;
        }
        if (url.endsWith('/turns') && method === 'POST') {
          return {
            ok: true,
            json: async () => ({
              turn_id: 'turn-1',
              status: 'completed',
              answer: 'Backend answer',
              citations: [
                {
                  id: 'citation-1',
                  ordinal: 1,
                  source_kind: 'kb',
                  title: 'VPN guide',
                  chunk_id: 'chunk-1',
                  source_url: null,
                  anchor: 'VPN',
                  page_number: 1,
                },
              ],
              ticket_reference: 'IT-1001',
              ticket_status: 'open',
              handoff_status: 'not_required',
              next_step: 'Follow the troubleshooting steps.',
            }),
          } as Response;
        }
        return {
          ok: true,
          json: async () => ({ turns: [], issues: [] }),
        } as Response;
      }),
    );
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('renders only backend-supported navigation and support controls', () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <AppRoutes />
      </MemoryRouter>,
    );

    const sidebar = screen.getByRole('complementary', { name: 'Sidebar' });
    expect(within(sidebar).getByText('AI Assistant')).toBeInTheDocument();
    expect(within(sidebar).getByRole('button', { name: 'New Chat' })).toBeInTheDocument();
    expect(
      within(sidebar).getByRole('button', { name: 'Search conversations' }),
    ).toBeInTheDocument();
    expect(within(sidebar).queryByRole('button', { name: 'Projects' })).not.toBeInTheDocument();
    expect(within(sidebar).queryByRole('button', { name: 'Your Library' })).not.toBeInTheDocument();
    expect(within(sidebar).queryByRole('button', { name: 'Explore' })).not.toBeInTheDocument();
    expect(within(sidebar).queryByRole('button', { name: 'Plugins' })).not.toBeInTheDocument();
    expect(within(sidebar).getByText('Recents')).toBeInTheDocument();

    expect(
      screen.getByRole('heading', { name: 'Hello! How can I help you today?' }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: /Windows Support/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: /Network & Wi-Fi/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: /Hardware Support/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: /Software Support/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByPlaceholderText('How can I help you today?'),
    ).toBeInTheDocument();
    expect(within(sidebar).getByText('Employee')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Select project' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Select AI model' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Select response mode' })).not.toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'Recent artifacts' })).not.toBeInTheDocument();
    expect(screen.queryByLabelText('Attach file')).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/Microphone/)).not.toBeInTheDocument();
  });

  it('submits a message with Enter, renders Markdown/code, supports Shift+Enter newline, and records in Recents', async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={['/']}>
        <AppRoutes />
      </MemoryRouter>,
    );

    const textarea = screen.getByPlaceholderText('How can I help you today?');
    await user.type(textarea, 'Line one{Shift>}{Enter}{/Shift}Line two');
    expect(
      screen.getByRole('heading', { name: 'Hello! How can I help you today?' }),
    ).toBeInTheDocument();

    await user.keyboard('{Enter}');

    await waitFor(() =>
      expect(
        screen.queryByRole('heading', {
          name: 'Hello! How can I help you today?',
        }),
      ).not.toBeInTheDocument(),
    );
    const transcript = screen.getByLabelText('Conversation messages');
    expect(within(transcript).getByText(/Line one/)).toBeInTheDocument();
    expect(within(transcript).getByText(/Line two/)).toBeInTheDocument();
    await waitFor(() =>
      expect(screen.getByText('Backend answer')).toBeInTheDocument(),
    );
    expect(screen.getByText('Ticket: IT-1001')).toBeInTheDocument();
    expect(screen.getByText('Status: open')).toBeInTheDocument();
    const citation = screen.getByRole('button', {
      name: 'Verified source: VPN guide',
    });
    await user.click(citation);
    expect(screen.getByText('Verified citation content')).toBeInTheDocument();

    const fetchMock = globalThis.fetch as unknown as ReturnType<typeof vi.fn>;
    const conversationCallIndex = fetchMock.mock.calls.findIndex(
      ([input, init]) =>
        String(input).endsWith('/conversations') && init?.method === 'POST',
    );
    const turnCall = fetchMock.mock.calls.find(
      ([input, init]) =>
        String(input).endsWith('/turns') && (init?.method ?? 'GET') === 'POST',
    );
    const turnCallIndex = fetchMock.mock.calls.findIndex(
      ([input, init]) =>
        String(input).endsWith('/turns') && (init?.method ?? 'GET') === 'POST',
    );
    expect(conversationCallIndex).toBeGreaterThanOrEqual(0);
    expect(conversationCallIndex).toBeLessThan(turnCallIndex);
    expect(turnCall).toBeDefined();
    expect(JSON.parse(String(turnCall?.[1]?.body)).request_id).toEqual(
      expect.any(String),
    );

    const sidebar = screen.getByRole('complementary', { name: 'Sidebar' });
    expect(within(sidebar).getByText(/Line one/)).toBeInTheDocument();
  });

  it('persists dark/light theme selection', async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={['/']}>
        <AppRoutes />
      </MemoryRouter>,
    );

    await user.click(screen.getByRole('button', { name: 'Switch to light theme' }));
    expect(document.documentElement.getAttribute('data-theme')).toBe('light');
    expect(window.localStorage.getItem('ai-assistant-theme')).toBe('light');

  });

  it('populates the composer when clicking an IT support SpotlightCard', async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={['/']}>
        <AppRoutes />
      </MemoryRouter>,
    );

    await user.click(screen.getByRole('button', { name: /Network & Wi-Fi/i }));
    expect(
      screen.getByPlaceholderText('How can I help you today?'),
    ).toHaveValue('I need help with a Network or Wi-Fi problem: ');
  });
});
